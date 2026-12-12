# Lokale "Produktiv-Umgebung" auf Docker Desktop: Ingress, cert-manager mit eigener CA,
# Keycloak, Argo CD, Rancher und der Baukasten per GitOps (k8s/gitops-lokal).
# Idempotent: ein zweiter Lauf bringt alles auf den Stand dieser Dateien.
#
# Aufruf im Baukasten-Ordner:
#     powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\plattform.ps1
# Voraussetzungen: Docker Desktop mit Kubernetes (Kontext docker-desktop), helm, rund 8 GB
# Speicher für WSL (.wslconfig: memory=8GB), Image baukasten:lokal (baut k8s\lokal\deploy.ps1).
# -ThemeNeu startet Keycloak neu, damit Änderungen an keycloak-theme\ sichtbar werden.
# Zugangsdaten stehen in zugaenge.env (wird beim ersten Lauf mit Zufallswerten angelegt).
param([string]$Zweig = "main", [switch]$ThemeNeu)

$ErrorActionPreference = "Stop"
$hier = $PSScriptRoot
Set-Location $hier
function Schritt([string]$t) { Write-Host ""; Write-Host "==> $t" -ForegroundColor Cyan }
function Pruefe([string]$was) { if ($LASTEXITCODE -ne 0) { throw "$was ist fehlgeschlagen (Exit-Code $LASTEXITCODE)." } }
function Zufall([int]$n) { $b = New-Object byte[] $n; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); ($b | % { $_.ToString("x2") }) -join "" }
$utf8 = New-Object Text.UTF8Encoding($false)
function Schreibe([string]$pfad, [string]$text) { [IO.File]::WriteAllText($pfad, $text.Replace("`r", ""), $utf8) }
# Secret/ConfigMap idempotent anlegen: kubectl create ... --dry-run=client -o yaml | kubectl apply
function Anlegen { & kubectl @args --dry-run=client -o yaml | kubectl apply -f - | Out-Host; Pruefe "kubectl $($args[0..3] -join ' ')" }

Schritt "Kubernetes pruefen"
kubectl config use-context docker-desktop | Out-Null; Pruefe "Kontext docker-desktop"
kubectl get nodes | Out-Host; Pruefe "Kubernetes erreichbar"

$zugaenge = Join-Path $hier "zugaenge.env"
if (-not (Test-Path $zugaenge)) {
    Schritt "Zugangsdaten anlegen (zugaenge.env)"
    $namen = "KEYCLOAK_ADMIN_PASSWORD","KEYCLOAK_DB_PASSWORD","KEREM_PASSWORD","ARGOCD_CLIENT_SECRET","RANCHER_CLIENT_SECRET",
             "BAUKASTEN_CLIENT_SECRET","RANCHER_BOOTSTRAP_PASSWORD","BAUKASTEN_GITOPS_SECRET_KEY","BAUKASTEN_GITOPS_DB_PASSWORD","BAUKASTEN_GITOPS_REDIS_PASSWORD"
    Schreibe $zugaenge ((($namen | % { "$_=$(Zufall 18)" }) -join "`n") + "`n")
}
$z = @{}; Get-Content $zugaenge | ? { $_ -match "=" } | % { $k, $v = $_ -split "=", 2; $z[$k] = $v }

Schritt "Helm-Repositories"
helm repo add ingress-nginx https://kubernetes.github.io/ingress-nginx --force-update | Out-Null
helm repo add jetstack https://charts.jetstack.io --force-update | Out-Null
helm repo add argo https://argoproj.github.io/argo-helm --force-update | Out-Null
helm repo add rancher-stable https://releases.rancher.com/server-charts/stable --force-update | Out-Null
helm repo update | Out-Null; Pruefe "helm repo update"

Schritt "Ingress (ingress-nginx) und cert-manager"
# CF-Connecting-IP (Cloudflare-Tunnel) nur aus dem Pod-Netz glauben (ingress-nginx.yaml)
$podNetz = (kubectl get nodes -o jsonpath='{.items[0].spec.podCIDR}') -join ""
if (-not $podNetz) { $podNetz = "10.0.0.0/8" }
helm upgrade --install ingress-nginx ingress-nginx/ingress-nginx --version 4.15.1 -n ingress-nginx --create-namespace -f ingress-nginx.yaml --set-string "controller.config.proxy-real-ip-cidr=$podNetz" --wait --timeout 8m | Out-Null; Pruefe "ingress-nginx"
helm upgrade --install cert-manager jetstack/cert-manager --version v1.21.3 -n cert-manager --create-namespace -f cert-manager.yaml --wait --timeout 8m | Out-Null; Pruefe "cert-manager"

Schritt "Lokale Zertifizierungsstelle"
kubectl apply -f ca.yaml | Out-Host; Pruefe "ca.yaml"
kubectl -n cert-manager wait --for=condition=Ready certificate/lokal-ca --timeout=120s | Out-Null; Pruefe "CA-Zertifikat"
$caPem = [Text.Encoding]::ASCII.GetString([Convert]::FromBase64String((kubectl -n cert-manager get secret lokal-ca -o jsonpath='{.data.ca\.crt}')))
Schreibe (Join-Path $hier "lokal-ca.crt") $caPem

Schritt "DNS im Cluster: *.localhost auf den Ingress"
$corefile = (kubectl -n kube-system get configmap coredns -o jsonpath='{.data.Corefile}') -join "`n"
if ($corefile -notmatch "\.localhost") {
    Schreibe (Join-Path $hier "coredns-original.Corefile") $corefile
    kubectl -n kube-system create configmap coredns --from-file=Corefile=coredns.Corefile --dry-run=client -o yaml | kubectl apply -f - | Out-Null
    Pruefe "CoreDNS"
    kubectl -n kube-system rollout restart deploy/coredns | Out-Null
    kubectl -n kube-system rollout status deploy/coredns --timeout=120s | Out-Null
}

Schritt "Keycloak"
kubectl create namespace keycloak --dry-run=client -o yaml | kubectl apply -f - | Out-Null
Anlegen -n keycloak create secret generic keycloak-geheim "--from-literal=KEYCLOAK_ADMIN_PASSWORD=$($z.KEYCLOAK_ADMIN_PASSWORD)" "--from-literal=KEYCLOAK_DB_PASSWORD=$($z.KEYCLOAK_DB_PASSWORD)"
Anlegen -n keycloak create secret generic keycloak-realm-geheim "--from-literal=KEREM_PASSWORD=$($z.KEREM_PASSWORD)" "--from-literal=ARGOCD_CLIENT_SECRET=$($z.ARGOCD_CLIENT_SECRET)" "--from-literal=RANCHER_CLIENT_SECRET=$($z.RANCHER_CLIENT_SECRET)" "--from-literal=BAUKASTEN_CLIENT_SECRET=$($z.BAUKASTEN_CLIENT_SECRET)"
Anlegen -n keycloak create configmap keycloak-realm --from-file=realm-baukasten.json
# Zentrale Anmeldeseite in Baukasten-Farben: alle Dateien aus keycloak-theme\baukasten, "/" im Schlüssel als "__"
$themeOrdner = Join-Path $hier "keycloak-theme\baukasten"
$themeDateien = Get-ChildItem $themeOrdner -Recurse -File | % {
    $rel = $_.FullName.Substring($themeOrdner.Length + 1).Replace("\", "/")
    "--from-file=$($rel.Replace('/', '__'))=$($_.FullName)"
}
Anlegen -n keycloak create configmap keycloak-theme @themeDateien
kubectl apply -f keycloak.yaml | Out-Host; Pruefe "keycloak.yaml"
kubectl -n keycloak rollout status deploy/keycloak --timeout=600s | Out-Null; Pruefe "Start von Keycloak"
# Der Realm-Import überspringt vorhandene Realms: Theme und Sprache hier setzen.
$kc = "/opt/keycloak/bin/kcadm.sh"
kubectl -n keycloak exec deploy/keycloak -- $kc config credentials --server http://localhost:8080 --realm master --user admin --password $z.KEYCLOAK_ADMIN_PASSWORD --config /tmp/kc.cfg | Out-Null
Pruefe "Anmeldung kcadm"
kubectl -n keycloak exec deploy/keycloak -- $kc update realms/baukasten -s loginTheme=baukasten -s internationalizationEnabled=true -s defaultLocale=de --config /tmp/kc.cfg
Pruefe "Theme fuer Realm baukasten"
# Keycloak hält Themes im Speicher: nach Änderungen am Theme neu starten.
if ($ThemeNeu) { kubectl -n keycloak rollout restart deploy/keycloak | Out-Null; kubectl -n keycloak rollout status deploy/keycloak --timeout=600s | Out-Null }

Schritt "Argo CD"
$ingressIp = kubectl -n ingress-nginx get svc ingress-nginx-controller -o jsonpath='{.spec.clusterIP}'
$caEingerueckt = ($caPem.Trim() -split "`r?`n" | % { "        $_" }) -join "`n"
$werte = (Get-Content argocd.yaml -Raw).Replace("__INGRESS_IP__", $ingressIp).Replace("        __LOKAL_CA__", $caEingerueckt)
$tmpWerte = Join-Path $env:TEMP "plattform-argocd.yaml"; $tmpGeheim = Join-Path $env:TEMP "plattform-argocd-geheim.yaml"
Schreibe $tmpWerte $werte
Schreibe $tmpGeheim "configs:`n  secret:`n    extra:`n      oidc.keycloak.clientSecret: `"$($z.ARGOCD_CLIENT_SECRET)`"`n"
try {
    helm upgrade --install argocd argo/argo-cd --version 10.20.6 -n argocd --create-namespace -f $tmpWerte -f $tmpGeheim --wait --timeout 10m | Out-Null
    Pruefe "Argo CD"
} finally { Remove-Item $tmpWerte, $tmpGeheim -ErrorAction SilentlyContinue }

Schritt "Rancher"
kubectl create namespace cattle-system --dry-run=client -o yaml | kubectl apply -f - | Out-Null
Anlegen -n cattle-system create secret generic tls-ca --from-file=cacerts.pem=lokal-ca.crt
Anlegen -n cattle-system create secret generic tls-ca-additional --from-file=ca-additional.pem=lokal-ca.crt
helm upgrade --install rancher rancher-stable/rancher --version 2.16.0 -n cattle-system -f rancher.yaml --set-string "bootstrapPassword=$($z.RANCHER_BOOTSTRAP_PASSWORD)" --wait --timeout 15m | Out-Null
Pruefe "Rancher"
# Anmeldung über Keycloak; Gruppe plattform-admins wird Rancher-Admin.
kubectl create namespace cattle-global-data --dry-run=client -o yaml | kubectl apply -f - | Out-Null
Anlegen -n cattle-global-data create secret generic keycloakoidcconfig-clientsecret "--from-literal=clientsecret=$($z.RANCHER_CLIENT_SECRET)"
kubectl apply -f rancher-auth.yaml | Out-Host; Pruefe "rancher-auth.yaml"

Schritt "Baukasten per GitOps (Namespace baukasten-gitops, Zweig $Zweig)"
kubectl create namespace baukasten-gitops --dry-run=client -o yaml | kubectl apply -f - | Out-Null
$db = $z.BAUKASTEN_GITOPS_DB_PASSWORD; $rp = $z.BAUKASTEN_GITOPS_REDIS_PASSWORD
Anlegen -n baukasten-gitops create secret generic baukasten-secret "--from-literal=SECRET_KEY=$($z.BAUKASTEN_GITOPS_SECRET_KEY)" "--from-literal=POSTGRES_PASSWORD=$db" "--from-literal=DATABASE_URL=postgres://baukasten:$db@baukasten-db:5432/baukasten" "--from-literal=REDIS_PASSWORD=$rp" "--from-literal=REDIS_URL=redis://:$rp@baukasten-redis:6379/0" "--from-literal=OIDC_CLIENT_SECRET=$($z.BAUKASTEN_CLIENT_SECRET)" "--from-literal=ADMIN_USERNAME=admin" "--from-literal=ADMIN_PASSWORD=$($z.KEREM_PASSWORD)"
Anlegen -n baukasten-gitops create configmap lokal-ca --from-file=ca.crt=lokal-ca.crt
(Get-Content argocd-app.yaml -Raw).Replace("targetRevision: main", "targetRevision: $Zweig") | kubectl apply -f - | Out-Host
Pruefe "Argo-CD-Application"

# Öffentlicher Zugang über Cloudflare (tunnel.ps1): Einstellungen nach dem Neuanlegen wieder setzen
if (Test-Path (Join-Path $hier "tunnel.env")) {
    Schritt "Cloudflare-Tunnel erneuern (tunnel.env vorhanden)"
    & (Join-Path $hier "tunnel.ps1") -Erneuern
}

Schritt "Fertig"
Write-Host "Keycloak   https://keycloak.localhost/admin   admin / KEYCLOAK_ADMIN_PASSWORD"
Write-Host "Argo CD    https://argocd.localhost           'Log in via Keycloak'"
Write-Host "Rancher    https://rancher.localhost          'Log in with Keycloak'"
Write-Host "Baukasten  https://baukasten.localhost        Anmeldung ueber Keycloak (GitOps-Instanz)"
Write-Host "Person in Keycloak: kerem / KEREM_PASSWORD (Werte in $zugaenge)"
Write-Host "Browser-Warnungen weg: lokal-ca.crt einmal importieren (README.md)."
