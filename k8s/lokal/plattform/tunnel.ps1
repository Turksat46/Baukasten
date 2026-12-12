# Macht den Baukasten der lokalen Plattform über einen Cloudflare-Tunnel von außen erreichbar:
#   https://baukasten.<domain>   der Baukasten (GitOps-Instanz aus k8s/gitops-lokal)
#   https://login.<domain>       nur die Keycloak-Anmeldung (Realm baukasten)
# Argo CD, Rancher und die Keycloak-Admin-Konsole bleiben nur lokal erreichbar.
#
# Aufruf im Baukasten-Ordner (vorher einmal plattform.ps1, das setzt Keycloak und ingress-nginx passend):
#     powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\tunnel.ps1 -Domain example.de
#     ... -Aus          Tunnel im Cluster entfernen, Baukasten wieder nur lokal
#     ... -Erneuern     mit den Werten aus tunnel.env erneut anwenden (ruft plattform.ps1 selbst auf)
#
# Voraussetzungen: eine Domain bei Cloudflare, cloudflared auf diesem PC
# (winget install --id Cloudflare.cloudflared). Beim ersten Lauf öffnet "cloudflared tunnel login"
# den Browser: dort selbst bei Cloudflare anmelden und die Domain wählen.
# Das Zertifikat (cert.pem) und die Zugangsdatei des Tunnels bleiben in %USERPROFILE%\.cloudflared,
# die gewählten Werte in tunnel.env (beides nicht im Repository).
param(
    [string]$Domain,
    [string]$BaukastenName = "baukasten",
    [string]$LoginName = "login",
    [string]$TunnelName = "baukasten-lokal",
    [switch]$Aus,
    [switch]$Erneuern
)

$ErrorActionPreference = "Stop"
# UTF-8 in beide Richtungen: JSON aus Keycloak und Text, der per stdin an kubectl exec geht
$OutputEncoding = New-Object Text.UTF8Encoding($false)
[Console]::OutputEncoding = $OutputEncoding
$hier = $PSScriptRoot
Set-Location $hier
function Schritt([string]$t) { Write-Host ""; Write-Host "==> $t" -ForegroundColor Cyan }
function Pruefe([string]$was) { if ($LASTEXITCODE -ne 0) { throw "$was ist fehlgeschlagen (Exit-Code $LASTEXITCODE)." } }
$utf8 = New-Object Text.UTF8Encoding($false)
function Schreibe([string]$pfad, [string]$text) { [IO.File]::WriteAllText($pfad, $text.Replace("`r", ""), $utf8) }
function Anlegen { & kubectl @args --dry-run=client -o yaml | kubectl apply -f - | Out-Host; Pruefe "kubectl $($args[0..3] -join ' ')" }
function Lies-Env([string]$pfad) { $w = @{}; Get-Content $pfad | ? { $_ -match "=" } | % { $k, $v = $_ -split "=", 2; $w[$k.Trim()] = $v.Trim() }; $w }

$tunnelEnv = Join-Path $hier "tunnel.env"
$zugaenge = Join-Path $hier "zugaenge.env"
$lokaleHosts = @("baukasten.localhost")

if ($Erneuern -or $Aus) {
    if (-not (Test-Path $tunnelEnv)) { throw "tunnel.env fehlt: zuerst tunnel.ps1 -Domain <domain> ausfuehren." }
    $t = Lies-Env $tunnelEnv
    $TunnelName = $t.TUNNEL_NAME; $baukastenHost = $t.BAUKASTEN_HOST; $loginHost = $t.LOGIN_HOST; $tunnelId = $t.TUNNEL_ID
} else {
    if (-not $Domain) { throw "Bitte -Domain angeben, z. B. -Domain example.de (Domain bei Cloudflare)." }
    $Domain = $Domain.Trim().TrimEnd(".").ToLower()
    if ($Domain -notmatch '^[a-z0-9-]+(\.[a-z0-9-]+)+$') { throw "'$Domain' ist keine gueltige Domain." }
    $baukastenHost = "$BaukastenName.$Domain"; $loginHost = "$LoginName.$Domain"
}
$z = Lies-Env $zugaenge

Schritt "Kubernetes pruefen"
kubectl config use-context docker-desktop | Out-Null; Pruefe "Kontext docker-desktop"
kubectl get nodes | Out-Host; Pruefe "Kubernetes erreichbar"

# ---------------------------------------------------------------------------------------------
# Hilfen für Keycloak, CoreDNS und Argo CD
# ---------------------------------------------------------------------------------------------
$kc = "/opt/keycloak/bin/kcadm.sh"
function Keycloak-Anmelden {
    kubectl -n keycloak exec deploy/keycloak -- $kc config credentials --server http://localhost:8080 --realm master --user admin --password $z.KEYCLOAK_ADMIN_PASSWORD --config /tmp/kc.cfg | Out-Null
    Pruefe "Anmeldung kcadm"
}
# Redirect-URIs des Clients baukasten: lokale Adresse immer, öffentliche nur bei eingeschaltetem Tunnel
function Keycloak-Adressen([string[]]$hosts) {
    $json = (kubectl -n keycloak exec deploy/keycloak -- $kc get clients -r baukasten -q clientId=baukasten --fields id --config /tmp/kc.cfg) -join ""
    Pruefe "Client baukasten lesen"
    $id = @($json | ConvertFrom-Json)[0].id
    # ganzen Client lesen und vollständig zurückschreiben (update -f ersetzt, statt zu mischen)
    $client = (kubectl -n keycloak exec deploy/keycloak -- $kc get "clients/$id" -r baukasten --config /tmp/kc.cfg) -join "`n" | ConvertFrom-Json
    Pruefe "Client baukasten lesen"
    $client.redirectUris = [string[]]@($hosts | % { "https://$_/oidc/callback/" })
    $client.webOrigins = [string[]]@($hosts | % { "https://$_" })
    $client.attributes | Add-Member -Force NoteProperty "post.logout.redirect.uris" (($hosts | % { "https://$_/*" }) -join "##")
    # Als Base64 im Argument: PowerShell 5.1 zerlegt Anführungszeichen in Argumenten und setzt
    # beim Weiterleiten über stdin ein BOM davor.
    $b64 = [Convert]::ToBase64String($utf8.GetBytes(($client | ConvertTo-Json -Depth 30 -Compress)))
    kubectl -n keycloak exec deploy/keycloak -- sh -c "echo $b64 | base64 -d > /tmp/client.json && $kc update clients/$id -r baukasten -f /tmp/client.json --config /tmp/kc.cfg"
    Pruefe "Redirect-URIs setzen"
}
function CoreDns-Setzen([string]$loginHostOderLeer) {
    $corefile = (kubectl -n kube-system get configmap coredns -o jsonpath='{.data.Corefile}') -join "`n"
    $zeilen = @($corefile -split "`n" | ? { $_ -notmatch "# tunnel.ps1" })
    if ($loginHostOderLeer) {
        $muster = [regex]::Escape($loginHostOderLeer)
        $neu = "    rewrite stop name regex ^$muster\.?$ ingress-nginx-controller.ingress-nginx.svc.cluster.local answer auto # tunnel.ps1"
        $i = -1
        for ($n = 0; $n -lt $zeilen.Count; $n++) { if ($zeilen[$n] -match "rewrite .*localhost") { $i = $n; break } }
        if ($i -lt 0) { throw "CoreDNS hat keine Regel fuer *.localhost: zuerst plattform.ps1 ausfuehren." }
        $zeilen = $zeilen[0..$i] + $neu + $zeilen[($i + 1)..($zeilen.Count - 1)]
    }
    $neuDatei = ($zeilen -join "`n")
    if ($neuDatei.Trim() -eq $corefile.Trim()) { return }
    $tmp = Join-Path $env:TEMP "tunnel-Corefile"; Schreibe $tmp $neuDatei
    try { kubectl -n kube-system create configmap coredns --from-file=Corefile=$tmp --dry-run=client -o yaml | kubectl apply -f - | Out-Null; Pruefe "CoreDNS" }
    finally { Remove-Item $tmp -ErrorAction SilentlyContinue }
    kubectl -n kube-system rollout restart deploy/coredns | Out-Null
    kubectl -n kube-system rollout status deploy/coredns --timeout=120s | Out-Null
}
# Einstellungen des Baukastens als kustomize-Patch in der Argo-CD-Application (Git bleibt ohne Domain)
function ArgoCd-Patch([object[]]$patches) {
    $tmp = Join-Path $env:TEMP "tunnel-argo-patch.json"
    $inhalt = @{ spec = @{ source = @{ kustomize = @{ patches = $patches } } } } | ConvertTo-Json -Depth 10 -Compress
    Schreibe $tmp $inhalt
    try { kubectl -n argocd patch application baukasten --type merge --patch-file $tmp | Out-Host; Pruefe "Argo-CD-Application anpassen" }
    finally { Remove-Item $tmp -ErrorAction SilentlyContinue }
    kubectl -n argocd annotate application baukasten argocd.argoproj.io/refresh=normal --overwrite | Out-Null
}
function Warte-Auf-Config([string]$erwartet) {
    $bis = (Get-Date).AddMinutes(4)
    while ((Get-Date) -lt $bis) {
        $issuer = (kubectl -n baukasten-gitops get configmap baukasten-config -o jsonpath='{.data.OIDC_ISSUER}') -join ""
        if ($issuer -eq $erwartet) { break }
        Start-Sleep -Seconds 5
    }
    if ($issuer -ne $erwartet) { throw "Argo CD hat die Einstellungen nach 4 Minuten nicht uebernommen (OIDC_ISSUER=$issuer). In https://argocd.localhost nachsehen." }
    # Umgebungsvariablen gelten erst in neuen Pods
    kubectl -n baukasten-gitops delete pod -l app=baukasten --wait=false | Out-Null
    kubectl -n baukasten-gitops rollout status deploy/baukasten --timeout=300s | Out-Null; Pruefe "Neustart Baukasten"
}

# ---------------------------------------------------------------------------------------------
if ($Aus) {
    Schritt "Tunnel im Cluster entfernen"
    kubectl delete namespace cloudflared --ignore-not-found | Out-Host
    kubectl -n baukasten-gitops delete ingress baukasten-oeffentlich --ignore-not-found | Out-Host
    kubectl -n keycloak delete ingress keycloak-login-oeffentlich --ignore-not-found | Out-Host
    Schritt "Baukasten wieder nur lokal (Argo CD, Keycloak, CoreDNS)"
    $tmp = Join-Path $env:TEMP "tunnel-argo-patch.json"
    Schreibe $tmp '{"spec":{"source":{"kustomize":{"patches":null}}}}'
    try { kubectl -n argocd patch application baukasten --type merge --patch-file $tmp | Out-Host; Pruefe "Argo-CD-Application" }
    finally { Remove-Item $tmp -ErrorAction SilentlyContinue }
    kubectl -n argocd annotate application baukasten argocd.argoproj.io/refresh=normal --overwrite | Out-Null
    Warte-Auf-Config "https://keycloak.localhost/realms/baukasten"
    Keycloak-Anmelden; Keycloak-Adressen $lokaleHosts
    CoreDns-Setzen ""
    Remove-Item $tunnelEnv
    Write-Host ""
    Write-Host "Fertig. Der Tunnel '$TunnelName' und die DNS-Eintraege bei Cloudflare bestehen weiter (ohne Verbindung"
    Write-Host "liefert Cloudflare Fehler 1033). Ganz loeschen: cloudflared tunnel delete $TunnelName und die"
    Write-Host "CNAME-Eintraege $baukastenHost und $loginHost im Cloudflare-Dashboard."
    return
}

# ---------------------------------------------------------------------------------------------
Schritt "Vor dem Freischalten: Zugangsdaten pruefen"
$schwach = @($z.GetEnumerator() | ? { $_.Value.Length -lt 16 } | % { $_.Key })
if ($schwach) { throw "Zu kurze Werte in zugaenge.env: $($schwach -join ', '). Mindestens 16 Zeichen, dann plattform.ps1 laufen lassen." }
$ingressCfg = (kubectl -n ingress-nginx get configmap ingress-nginx-controller -o jsonpath='{.data.enable-real-ip}') -join ""
$keycloakStrict = (kubectl -n keycloak get deploy keycloak -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="KC_HOSTNAME_STRICT")].value}') -join ""
if ($ingressCfg -ne "true" -or $keycloakStrict -ne "false") {
    throw "ingress-nginx oder Keycloak sind noch auf dem alten Stand: zuerst plattform.ps1 laufen lassen."
}
# Lokale Konten im Baukasten mit naheliegenden Passwörtern (Name, admin, test …) stoppen das Freischalten
$pruefung = @'
from django.contrib.auth import get_user_model
naheliegend = ["admin", "administrator", "test", "test123", "passwort", "password", "123456", "12345678", "baukasten", "kerem", "demo", "geheim"]
for u in get_user_model().objects.filter(is_active=True):
    if u.has_usable_password() and any(u.check_password(p) for p in naheliegend + [u.username, u.username + "123"]):
        print("SCHWACH:" + u.username)
'@
# lstrip: PowerShell 5.1 setzt beim Weiterleiten über stdin ein BOM davor
$ausgabe = $pruefung | kubectl -n baukasten-gitops exec -i deploy/baukasten -c web -- python manage.py shell -c "import sys; exec(sys.stdin.read().lstrip(chr(0xfeff)))"
Pruefe "Passwortpruefung im Baukasten"
$konten = @($ausgabe | ? { $_ -like "SCHWACH:*" } | % { $_.Substring(8) })
if ($konten) { throw "Diese Konten im Baukasten haben ein naheliegendes Passwort: $($konten -join ', '). Erst aendern oder deaktivieren (Baukasten /admin/)." }
Write-Host "Zugangsdaten in Ordnung."

if (-not $Erneuern) {
    Schritt "cloudflared und Tunnel '$TunnelName'"
    $cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
    if (-not $cf) { $cf = @("${env:ProgramFiles(x86)}\cloudflared\cloudflared.exe", "$env:ProgramFiles\cloudflared\cloudflared.exe") | ? { Test-Path $_ } | Select-Object -First 1 }
    if (-not $cf) { throw "cloudflared fehlt. Installieren: winget install --id Cloudflare.cloudflared (danach neues Fenster)." }
    $cfOrdner = Join-Path $env:USERPROFILE ".cloudflared"
    if (-not (Test-Path (Join-Path $cfOrdner "cert.pem"))) {
        Write-Host "Im Browser bei Cloudflare anmelden und die Domain $Domain waehlen ..." -ForegroundColor Yellow
        & $cf tunnel login; Pruefe "cloudflared tunnel login"
    }
    $roh = (& $cf tunnel list --output json --name $TunnelName) -join ""
    Pruefe "cloudflared tunnel list"
    $liste = if ($roh.Trim() -and $roh.Trim() -ne "null") { $roh | ConvertFrom-Json } else { @() }
    $tunnel = @($liste | ? { $_.name -eq $TunnelName -and -not $_.deleted_at }) | Select-Object -First 1
    if (-not $tunnel) {
        & $cf tunnel create $TunnelName | Out-Host; Pruefe "cloudflared tunnel create"
        $tunnel = @(((& $cf tunnel list --output json --name $TunnelName) -join "" | ConvertFrom-Json) | ? { $_.name -eq $TunnelName }) | Select-Object -First 1
    }
    $tunnelId = $tunnel.id
    $zugangDatei = Join-Path $cfOrdner "$tunnelId.json"
    if (-not (Test-Path $zugangDatei)) {
        # Tunnel gibt es schon (z. B. von einem anderen PC): Zugangsdatei neu holen
        & $cf tunnel token --cred-file $zugangDatei $TunnelName | Out-Null; Pruefe "cloudflared tunnel token"
    }
    foreach ($h in $baukastenHost, $loginHost) {
        & $cf tunnel route dns --overwrite-dns $TunnelName $h | Out-Host; Pruefe "DNS-Eintrag $h"
    }
    Schreibe $tunnelEnv "TUNNEL_NAME=$TunnelName`nTUNNEL_ID=$tunnelId`nBAUKASTEN_HOST=$baukastenHost`nLOGIN_HOST=$loginHost`n"
}
$zugangDatei = Join-Path (Join-Path $env:USERPROFILE ".cloudflared") "$tunnelId.json"

Schritt "Keycloak: Anmeldung unter https://$loginHost"
Keycloak-Anmelden
Keycloak-Adressen ($lokaleHosts + $baukastenHost)
CoreDns-Setzen $loginHost

Schritt "Ingresse fuer $baukastenHost und $loginHost"
(Get-Content (Join-Path $hier "tunnel-ingress.yaml") -Raw).Replace("__BAUKASTEN_HOST__", $baukastenHost).Replace("__LOGIN_HOST__", $loginHost) | kubectl apply -f - | Out-Host
Pruefe "tunnel-ingress.yaml"
kubectl -n baukasten-gitops wait --for=condition=Ready certificate/baukasten-oeffentlich-tls --timeout=120s | Out-Null; Pruefe "Zertifikat $baukastenHost"
kubectl -n keycloak wait --for=condition=Ready certificate/keycloak-login-oeffentlich-tls --timeout=120s | Out-Null; Pruefe "Zertifikat $loginHost"

Schritt "Baukasten: Hostname, CSRF und Anmeldung ueber $loginHost (Argo CD)"
$alleHosts = ($lokaleHosts + $baukastenHost)
$issuer = "https://$loginHost/realms/baukasten"
$patch = @(
    "- {op: replace, path: /data/ALLOWED_HOSTS, value: `"$($alleHosts -join ',')`"}",
    "- {op: replace, path: /data/CSRF_TRUSTED_ORIGINS, value: `"$(($alleHosts | % { "https://$_" }) -join ',')`"}",
    "- {op: replace, path: /data/OIDC_ISSUER, value: `"$issuer`"}"
) -join "`n"
ArgoCd-Patch @(@{ target = @{ kind = "ConfigMap"; name = "baukasten-config" }; patch = $patch })
Warte-Auf-Config $issuer

Schritt "cloudflared im Cluster"
if (-not (Test-Path $zugangDatei)) { throw "Zugangsdatei $zugangDatei fehlt: tunnel.ps1 -Domain <domain> erneut ausfuehren." }
kubectl apply -f (Join-Path $hier "tunnel.yaml") | Out-Host; Pruefe "tunnel.yaml"
Anlegen -n cloudflared create secret generic cloudflared-zugang "--from-file=credentials.json=$zugangDatei"
Anlegen -n cloudflared create configmap lokal-ca "--from-file=ca.crt=$(Join-Path $hier 'lokal-ca.crt')"
$cfg = Join-Path $env:TEMP "tunnel-config.yaml"
Schreibe $cfg ((Get-Content (Join-Path $hier "tunnel-config.yaml") -Raw).Replace("__TUNNEL_ID__", $tunnelId).Replace("__BAUKASTEN_HOST__", $baukastenHost).Replace("__LOGIN_HOST__", $loginHost))
try { Anlegen -n cloudflared create configmap cloudflared-config "--from-file=config.yaml=$cfg" }
finally { Remove-Item $cfg -ErrorAction SilentlyContinue }
kubectl -n cloudflared rollout restart deploy/cloudflared | Out-Null
kubectl -n cloudflared rollout status deploy/cloudflared --timeout=180s | Out-Null; Pruefe "Start von cloudflared"

Schritt "Fertig"
Write-Host "Baukasten   https://$baukastenHost      (Anmeldung ueber https://$loginHost)"
Write-Host "Lokal bleibt alles wie bisher; Argo CD, Rancher und die Keycloak-Admin-Konsole sind nur lokal erreichbar."
Write-Host "Wieder abschalten: tunnel.ps1 -Aus"
