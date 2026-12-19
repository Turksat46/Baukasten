# Sicherung der Datenbanken im lokalen Kubernetes (Docker Desktop), mit Probe-Wiederherstellung.
#
# Aufruf im Baukasten-Ordner:
#     powershell -ExecutionPolicy Bypass -File k8s\lokal\sicherung.ps1
#     powershell -ExecutionPolicy Bypass -File k8s\lokal\sicherung.ps1 -Ziel alle
#
# -Ziel baukasten   Baukasten von deploy.ps1 (Namespace baukasten), Standard wie bisher
# -Ziel gitops      GitOps-Baukasten von Argo CD (Namespace baukasten-gitops)
# -Ziel keycloak    Keycloak der Plattform (Namespace keycloak)
# -Ziel alle        alle drei; was nicht eingerichtet ist, wird übersprungen
# -OhneProbe        nur sichern, ohne Probe-Wiederherstellung (so rufen deploy.ps1 und ausrollen.ps1 es auf)
# -Behalten 20      so viele Sicherungen bleiben je Ziel liegen, ältere löscht das Skript
#
# Was passiert (je Ziel):
#   1. pg_dump im Datenbank-Pod (Format „custom“), Datei nach k8s\lokal\sicherungen\<präfix>-<zeit>.dump
#   2. Probe: dieselbe Sicherung in eine Test-Datenbank <db>_probe einspielen, Zeilen der wichtigsten
#      Tabellen mit dem Original vergleichen, Test-Datenbank wieder löschen
#   3. Aufräumen: nur eigene Dateien dieses Ziels (<präfix>-JJJJMMTT-HHMMSS.dump), die neuesten bleiben
# Die echte Datenbank wird nur gelesen. Sicherungen enthalten echte Daten: Der Ordner
# sicherungen\ steht in .gitignore und gehört nicht ins Repository.
# Ausgabe: die Pfade der neuen Sicherungsdateien (deploy.ps1 schreibt sie ins Protokoll).
#
# Zurückspielen (überschreibt die Datenbank!) steht im Betriebshandbuch, docs\BETRIEB.md.
param(
    [ValidateSet("baukasten", "gitops", "keycloak", "alle")][string]$Ziel = "baukasten",
    [switch]$OhneProbe,
    [ValidateRange(1, 1000)][int]$Behalten = 20
)

# Continue: Hinweise externer Programme auf stderr sind keine Fehler; geprüft wird $LASTEXITCODE.
$ErrorActionPreference = "Continue"
$hier = $PSScriptRoot
$ordner = Join-Path $hier "sicherungen"
New-Item -ItemType Directory -Force $ordner | Out-Null

# Namen wie in k8s\lokal\postgres.yaml (auch für k8s\gitops-lokal) und k8s\lokal\plattform\keycloak.yaml.
$baukastenTabellen = "builder_app builder_entity builder_field builder_record builder_page builder_script auth_user"
$alleZiele = [ordered]@{
    baukasten = @{ Ns = "baukasten"; App = "baukasten-db"; Benutzer = "baukasten"; Db = "baukasten"; Praefix = "baukasten"; Tabellen = $baukastenTabellen }
    gitops    = @{ Ns = "baukasten-gitops"; App = "baukasten-db"; Benutzer = "baukasten"; Db = "baukasten"; Praefix = "gitops"; Tabellen = $baukastenTabellen }
    keycloak  = @{ Ns = "keycloak"; App = "keycloak-db"; Benutzer = "keycloak"; Db = "keycloak"; Praefix = "keycloak"; Tabellen = "realm user_entity" }
}

# Immer gegen das lokale Kubernetes, auch wenn kubectl gerade auf einen anderen Cluster zeigt.
function Kube { & kubectl --context docker-desktop @args }

function Sichern($z) {
    $ns = $z.Ns
    $pod = Kube -n $ns get pod -l "app=$($z.App)" --field-selector=status.phase=Running -o jsonpath="{.items[0].metadata.name}" 2>$null
    # Fehlender Namespace ergibt eine leere Liste (Exit-Code 0); ein Fehler heißt: Cluster nicht erreichbar.
    # Das darf bei -Ziel alle nicht als „übersprungen“ durchgehen.
    if ($LASTEXITCODE -ne 0) { throw "kubectl ist fehlgeschlagen ($($z.Praefix), Exit-Code $LASTEXITCODE): Läuft Kubernetes in Docker Desktop?" }
    if (-not $pod) { return $null }
    $name = $z.Praefix + "-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".dump"
    $pfad = Join-Path $ordner $name

    Write-Host "==> Sicherung erstellen: $($z.Praefix) ($ns/$pod) -> $name" -ForegroundColor Cyan
    Kube -n $ns exec $pod '--' sh -c "pg_dump -U $($z.Benutzer) -Fc $($z.Db) > /tmp/sicherung.dump" | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "pg_dump ist fehlgeschlagen ($($z.Praefix))." }
    # kubectl cp mag keine Laufwerksbuchstaben: relativ zum Skriptordner kopieren
    Push-Location $hier
    try {
        Kube -n $ns cp "${pod}:/tmp/sicherung.dump" "sicherungen/$name" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Kopieren der Sicherung ist fehlgeschlagen ($($z.Praefix))." }
    } finally { Pop-Location }
    if (-not (Test-Path $pfad) -or (Get-Item $pfad).Length -eq 0) { throw "Die Sicherungsdatei $name ist leer ($($z.Praefix))." }
    $groesse = [math]::Round((Get-Item $pfad).Length / 1KB)
    Write-Host "Gespeichert: k8s\lokal\sicherungen\$name ($groesse KB)"

    if (-not $OhneProbe) {
        Write-Host "==> Probe: in eine Test-Datenbank wiederherstellen und vergleichen" -ForegroundColor Cyan
        $pruefung = @'
set -e
dropdb -U __BENUTZER__ --if-exists __DB___probe 2>/dev/null
createdb -U __BENUTZER__ __DB___probe
pg_restore -U __BENUTZER__ -d __DB___probe --no-owner /tmp/sicherung.dump
fehler=0
for t in __TABELLEN__; do
  a=$(psql -U __BENUTZER__ -d __DB__ -tAc "select count(*) from $t")
  b=$(psql -U __BENUTZER__ -d __DB___probe -tAc "select count(*) from $t")
  echo "$t: Original $a, wiederhergestellt $b"
  [ "$a" = "$b" ] || fehler=1
done
dropdb -U __BENUTZER__ __DB___probe
rm -f /tmp/sicherung.dump
exit $fehler
'@
        $pruefung = $pruefung.Replace("__BENUTZER__", $z.Benutzer).Replace("__DB__", $z.Db).Replace("__TABELLEN__", $z.Tabellen)
        # Base64-kodiert übergeben: PowerShell 5.1 verschluckt Anführungszeichen in Argumenten
        # und setzt beim Weiterleiten über stdin ein unsichtbares BOM vor die erste Zeile.
        $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($pruefung.Replace("`r", "")))
        Kube -n $ns exec $pod '--' sh -c "echo $b64 | base64 -d | sh" | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "Die Probe-Wiederherstellung ($($z.Praefix)) weicht vom Original ab oder ist fehlgeschlagen." }
        Write-Host "Probe bestanden: Die Sicherung lässt sich vollständig wiederherstellen." -ForegroundColor Green
    } else {
        Kube -n $ns exec $pod '--' rm -f /tmp/sicherung.dump | Out-Null
    }

    # Aufbewahrung: nur Dateien genau dieses Musters, nichts anderes im Ordner wird angefasst.
    $muster = '^' + [regex]::Escape($z.Praefix) + '-\d{8}-\d{6}\.dump$'
    Get-ChildItem -File $ordner | Where-Object { $_.Name -match $muster } | Sort-Object Name -Descending |
        Select-Object -Skip $Behalten | ForEach-Object {
            Remove-Item -LiteralPath $_.FullName
            Write-Host "  alte Sicherung entfernt: $($_.Name)"
        }
    return $pfad
}

$namen = if ($Ziel -eq "alle") { @($alleZiele.Keys) } else { @($Ziel) }
$fehler = @()
foreach ($n in $namen) {
    try {
        $pfad = Sichern $alleZiele[$n]
        if ($pfad) {
            $pfad
        } elseif ($Ziel -eq "alle") {
            Write-Host "==> $n übersprungen: kein laufender Datenbank-Pod im Namespace $($alleZiele[$n].Ns)." -ForegroundColor Yellow
        } else {
            throw "Kein laufender Datenbank-Pod für '$n' im Namespace $($alleZiele[$n].Ns) (läuft Kubernetes, ist es eingespielt?)."
        }
    } catch {
        # Bei -Ziel alle die übrigen Ziele trotzdem sichern, am Ende aber mit Fehler enden.
        if ($Ziel -ne "alle") { throw }
        Write-Host "FEHLER bei ${n}: $_" -ForegroundColor Red
        $fehler += $n
    }
}
if ($fehler) { throw "Sicherung fehlgeschlagen für: $($fehler -join ', ')." }
