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
Bevor es das Image wechselt, sichert es die Datenbank des GitOps-Baukastens
(`k8s\lokal\sicherung.ps1 -Ziel gitops -OhneProbe`, Datei unter `k8s\lokal\sicherungen\gitops-<zeit>.dump`);
schlägt die Sicherung fehl, rollt es nicht aus.

## Sichern

```powershell
powershell -ExecutionPolicy Bypass -File k8s\lokal\sicherung.ps1 -Ziel alle      # Baukasten, GitOps-Baukasten, Keycloak
powershell -ExecutionPolicy Bypass -File k8s\lokal\sicherung.ps1 -Ziel keycloak
```

Je Ziel bleiben die neuesten 20 Sicherungen liegen (`-Behalten`). Zurückspielen, auch Keycloak (vorher auf
0 Pods skalieren): `docs/BETRIEB.md`, Abschnitt 4.2.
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
