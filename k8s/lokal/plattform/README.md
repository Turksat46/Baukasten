# Lokale Produktiv-Umgebung (Docker Desktop)

Simuliert auf dem Laptop, wie der Baukasten in einer Firma läuft: Ingress mit TLS, eigene
Zertifizierungsstelle, Keycloak als Anmeldung für alles, Argo CD für GitOps und Rancher.
Der bisherige lokale Baukasten (`k8s\lokal\deploy.ps1`, http://localhost:8080) bleibt unverändert daneben.

| Dienst    | Adresse                         | Anmeldung                                 |
|-----------|---------------------------------|-------------------------------------------|
| Keycloak  | https://keycloak.localhost/admin | `admin` / `KEYCLOAK_ADMIN_PASSWORD`       |
| Argo CD   | https://argocd.localhost         | „Log in via Keycloak“                     |
| Rancher   | https://rancher.localhost        | „Log in with Keycloak“ (Notfall: `admin` / `RANCHER_BOOTSTRAP_PASSWORD`) |
| Baukasten | https://baukasten.localhost      | Keycloak, oder lokal `admin` / `KEREM_PASSWORD` |

Alle Werte stehen in `zugaenge.env` (nicht im Repository). In Keycloak (Realm `baukasten`)
gibt es die Person `kerem` mit den Gruppen `plattform-admins` (Admin in Argo CD und Rancher)
und `baukasten-designer` (Designer im Baukasten).

## Einrichten oder aktualisieren

```powershell
powershell -ExecutionPolicy Bypass -File k8s\lokal\deploy.ps1            # baut das Image baukasten:lokal
powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\plattform.ps1
```

`plattform.ps1 -Zweig <name>` lässt Argo CD einem anderen Git-Zweig folgen (Standard `main`).

## Zentrale Anmeldeseite (Keycloak-Theme)

`keycloak-theme/baukasten/login` ist ein Keycloak-Theme (Basis `base`) mit den Farben, der Schrift
(IBM Plex Sans) und dem Hell/Dunkel-Schalter des Baukastens. Das Layout ist bewusst anders als die
Baukasten-Anmeldung: Kopfleiste „Zentrale Anmeldung“, Karte in der Mitte mit „Weiter zu <App>“
(Name des Clients, z. B. Argo CD oder Rancher) und einem Hinweis zur gemeinsamen Anmeldung.
Es ist im Realm `baukasten` aktiv. Die Farben stehen oben in `resources/css/baukasten.css` und
entsprechen `builder/static/builder/theme.css`. Nach Änderungen:

```powershell
powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\plattform.ps1 -ThemeNeu
```

## Neuen Stand von main ausrollen

Argo CD holt die Manifeste aus Git, das Image baut aber dieser PC (es gibt keine Registry). Argo CD rollt nur
aus, wenn sich ein Manifest ändert; mit einem festen Image-Tag bleiben die Pods deshalb beim alten Stand,
auch nach einem Sync. Nach einem Merge auf main:

```powershell
powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\ausrollen.ps1
```

Das Skript baut `baukasten:<commit>` aus einem sauberen Abzug von main, trägt den Tag in die Argo-CD-Application
ein (`kustomize.images`) und wartet, bis Migration und neue Pods durch sind. Ist das Image schon gebaut, geht es
in Sekunden. Es hebt die zwei vorigen Images für ein Zurückrollen auf und löscht ältere.
`plattform.ps1` setzt die Application zurück auf `baukasten:lokal`; danach einmal `ausrollen.ps1` laufen lassen.

## So hängt es zusammen

- `*.localhost` zeigt im Browser auf diesen PC, dort nimmt ingress-nginx auf Port 80/443 an.
  Im Cluster leitet eine Regel in CoreDNS (`coredns.Corefile`) dieselben Namen auf den Ingress,
  damit Argo CD, Rancher und der Baukasten Keycloak unter derselben Adresse erreichen.
  Die ursprüngliche Datei sichert das Skript als `coredns-original.Corefile`.
- cert-manager stellt alle Zertifikate über die CA `lokal-ca` aus (`ca.yaml`).
- Argo CD rollt `k8s/gitops-lokal` aus: dieselben Manifeste wie produktiv (`k8s/app.yaml` usw.),
  Geheimnisse kommen wie in einer Firma nicht aus Git, sondern legt das Skript an.
  Reihenfolge per Sync-Wellen: Volumes, Datenbank und Redis, Migration (Hook), App.

## Von außen erreichbar machen (Cloudflare-Tunnel)

Veröffentlicht nur zwei Adressen; Argo CD, Rancher und die Keycloak-Admin-Konsole bleiben lokal:

| Adresse                      | Was                                                            |
|------------------------------|----------------------------------------------------------------|
| `https://baukasten.<domain>` | der Baukasten (GitOps-Instanz)                                 |
| `https://login.<domain>`     | nur die Keycloak-Anmeldung (`/realms/baukasten/`, `/resources/`) |

Voraussetzungen: eine Domain bei Cloudflare und `cloudflared` auf dem PC
(`winget install --id Cloudflare.cloudflared`). Einmal `plattform.ps1` mit diesem Stand laufen lassen
(Keycloak und ingress-nginx brauchen die neuen Einstellungen), dann:

```powershell
powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\tunnel.ps1 -Domain example.de
```

Beim ersten Lauf öffnet `cloudflared tunnel login` den Browser: selbst bei Cloudflare anmelden und die
Domain wählen. Das Skript

1. prüft vorher die Zugangsdaten (`zugaenge.env` mindestens 16 Zeichen je Wert) und bricht ab, wenn ein
   lokales Konto im Baukasten ein naheliegendes Passwort hat (Name, `admin`, `test` …);
2. legt den Tunnel `baukasten-lokal` und die DNS-Einträge an (Zugangsdatei bleibt in `%USERPROFILE%\.cloudflared`);
3. trägt `https://baukasten.<domain>` als Redirect-URI im Keycloak-Client `baukasten` ein und lässt
   `login.<domain>` im Cluster per CoreDNS auf den Ingress zeigen;
4. legt Ingresse für beide Namen an (`tunnel-ingress.yaml`, Zertifikate der lokalen CA);
5. setzt `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` und `OIDC_ISSUER=https://login.<domain>/realms/baukasten`
   als kustomize-Patch in der Argo-CD-Application (die Domain steht nicht in Git) und startet den Baukasten neu;
6. startet cloudflared im Namespace `cloudflared` (`tunnel.yaml`, Regeln in `tunnel-config.yaml`).

Die Werte merkt sich `tunnel.env` (nicht im Repository); `plattform.ps1` wendet sie am Ende wieder an.
Abschalten: `tunnel.ps1 -Aus` (Tunnel und DNS-Einträge bei Cloudflare bleiben, löschen mit
`cloudflared tunnel delete baukasten-lokal`).

So hängt es zusammen: cloudflared baut nur eine ausgehende Verbindung zu Cloudflare auf, am Router ist
kein Port offen. Es schickt die Anfragen über HTTPS an ingress-nginx und prüft dessen Zertifikat gegen die
lokale CA. Keycloak nimmt seine Adresse aus der Anfrage (`KC_HOSTNAME_STRICT=false`): Über
`keycloak.localhost` bleibt für Argo CD und Rancher alles wie bisher, über `login.<domain>` stellt Keycloak
Tokens mit diesem Aussteller aus. Auch lokal (https://baukasten.localhost) geht die Anmeldung danach über
`login.<domain>`. ingress-nginx nimmt die Adresse der Person aus `CF-Connecting-IP`, aber nur von Pods
(`proxy-real-ip-cidr` = podCIDR); sonst träfen die Sperre nach Fehlversuchen in Baukasten und Keycloak
alle zugleich.

Was danach öffentlich ist: die Anmeldeseiten (Keycloak mit Sperre nach Fehlversuchen, lokale Anmeldung
des Baukastens mit `LOGIN_MAX_FAILURES`), die API und der Designer-MCP (`/mcp/designer/`, nur mit
`bkd_…`-Token). Wer keinen Zugang braucht, sollte keinen Token haben; Tokens auf der Profilseite widerrufen.

**Ohne eigene Domain** gibt es nur Cloudflares Quick-Tunnel mit einer zufälligen
`*.trycloudflare.com`-Adresse, die sich bei jedem Start ändert. Dafür ist `tunnel.ps1` nicht gebaut:
Die Keycloak-Anmeldung bräuchte eine zweite feste Adresse. Für einen kurzen Blick von außen reicht der
alte lokale Baukasten (http://localhost:8080, lokale Anmeldung): `cloudflared tunnel --url
http://localhost:8080` und die angezeigte Adresse vorübergehend in `ALLOWED_HOSTS` und
`CSRF_TRUSTED_ORIGINS` von `k8s\lokal\kustomization.yaml` aufnehmen. Dort gibt es die Testkonten aus
`k8s\lokal\testkonten.env`: für die Zeit des Tunnels deaktivieren.

## Browser-Warnung abstellen

Die CA einmal für den eigenen Windows-Benutzer als vertrauenswürdig eintragen:

```powershell
Import-Certificate -FilePath k8s\lokal\plattform\lokal-ca.crt -CertStoreLocation Cert:\CurrentUser\Root
```

Wieder entfernen: `certmgr.msc` → Vertrauenswürdige Stammzertifizierungsstellen → „Baukasten Lokal CA“.

## Speicher sparen

Rancher braucht mit seinen Zusatzdiensten am meisten (rund 1 GB). Bei Bedarf pausieren:

```powershell
kubectl -n cattle-system scale deploy/rancher --replicas=0     # wieder an: --replicas=1
```

## Entfernen

```powershell
helm -n cattle-system uninstall rancher; helm -n argocd uninstall argocd
kubectl delete namespace baukasten-gitops keycloak argocd
helm -n cert-manager uninstall cert-manager; helm -n ingress-nginx uninstall ingress-nginx
kubectl -n kube-system create configmap coredns --from-file=Corefile=k8s\lokal\plattform\coredns-original.Corefile --dry-run=client -o yaml | kubectl apply -f -
```

Rancher hinterlässt weitere Namespaces (`cattle-*`, `fleet-*`); vollständig entfernt ihn das
offizielle Werkzeug `rancher-cleanup`.

Hinweis: ingress-nginx wird seit März 2026 nicht mehr weiterentwickelt. Es bleibt hier, weil die
Produktionsmanifeste (`k8s/app.yaml`, `k8s/networkpolicy.yaml`) darauf ausgelegt sind.
