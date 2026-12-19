# Neuen Stand von main in den GitOps-Baukasten (https://baukasten.localhost) ausrollen.
#
# Warum ein eigenes Skript: Argo CD rollt nur aus, wenn sich die Manifeste ändern. Das Image baut
# dieser PC (kein Registry-Zugriff); mit einem festen Tag wie "lokal" sähe Argo CD keine Änderung,
# und die Pods blieben beim alten Image. Deshalb bekommt jedes Image den Commit als Tag
# (baukasten:<sha>), und das Skript trägt ihn in die Argo-CD-Application ein. Argo CD sieht die
# Änderung, migriert (Sync-Hook) und tauscht die Pods ohne Ausfall.
# Vorher sichert es die Datenbank des GitOps-Baukastens (k8s\lokal\sicherung.ps1 -Ziel gitops);
# schlägt das fehl, bleibt alles beim alten Stand.
#
# Aufruf im Baukasten-Ordner:
#     powershell -ExecutionPolicy Bypass -File k8s\lokal\plattform\ausrollen.ps1
# -Zweig main      welcher Stand gebaut wird (Standard main)
# -Behalten 2      so viele ältere baukasten:<sha>-Images bleiben für ein Zurückrollen liegen
param([string]$Zweig = "main", [int]$Behalten = 2)

# Continue: git und docker schreiben Fortschritt nach stderr; Fehler prüft Pruefe über den Exit-Code.
$ErrorActionPreference = "Continue"
$wurzel = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
Set-Location $wurzel
function Schritt([string]$t) { Write-Host ""; Write-Host "==> $t" -ForegroundColor Cyan }
function Pruefe([string]$was) { if ($LASTEXITCODE -ne 0) { throw "$was ist fehlgeschlagen (Exit-Code $LASTEXITCODE)." } }

Schritt "Stand von $Zweig holen"
kubectl config use-context docker-desktop | Out-Null; Pruefe "Kontext docker-desktop"
git fetch origin $Zweig 2>&1 | Out-Host; Pruefe "git fetch"
$sha = (git rev-parse --short=12 "origin/$Zweig").Trim(); Pruefe "git rev-parse"
Write-Host "Commit $sha"

$image = "baukasten:$sha"
docker image inspect $image *> $null
if ($LASTEXITCODE -ne 0) {
    Schritt "Image $image bauen"
    # Aus einem sauberen Abzug des Commits bauen, nicht aus dem Arbeitsordner (lokale Änderungen bleiben draußen).
    $tmp = Join-Path $env:TEMP "baukasten-build-$sha"
    if (Test-Path $tmp) { git worktree remove --force $tmp 2>$null; Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue }
    git worktree add --detach $tmp "origin/$Zweig" 2>&1 | Out-Host; Pruefe "git worktree add"
    try {
        docker build --label "org.opencontainers.image.revision=$sha" -t $image $tmp 2>&1 | Out-Host; Pruefe "docker build"
    } finally {
        git worktree remove --force $tmp 2>&1 | Out-Null
    }
} else {
    Schritt "Image $image gibt es schon"
}

# Sichern, bevor Argo CD migriert. Immer, wenn sich das Image ändert und es die Datenbank schon gibt:
# Ob Migrationen anstehen, weiß erst der Sync-Hook von Argo CD; die Sicherung dauert lokal Sekunden.
$bisher = kubectl -n baukasten-gitops get deploy baukasten -o jsonpath='{.spec.template.spec.containers[0].image}' 2>$null
$dbPod = kubectl -n baukasten-gitops get pod -l app=baukasten-db -o name 2>$null
if ($bisher -eq $image) {
    Schritt "Image laeuft schon, keine Sicherung noetig"
} elseif (-not $dbPod) {
    Schritt "Noch keine Datenbank im Namespace baukasten-gitops, nichts zu sichern"
} else {
    Schritt "Datenbank sichern (vor der Migration)"
    try {
        $dateien = & (Join-Path $PSScriptRoot "..\sicherung.ps1") -Ziel gitops -OhneProbe
    } catch {
        throw "Die Sicherung ist fehlgeschlagen, es wird nicht ausgerollt: $_"
    }
    if (-not $dateien) { throw "Die Sicherung hat keine Datei erzeugt, es wird nicht ausgerollt." }
    Write-Host "Sicherung: $($dateien -join ', ')"
}

Schritt "Argo CD auf $image setzen"
$patch = Join-Path $env:TEMP "baukasten-argo-image.json"
[IO.File]::WriteAllText($patch, '{"spec":{"source":{"targetRevision":"' + $Zweig + '","kustomize":{"images":["ghcr.io/turksat46/baukasten=' + $image + '"]}}}}')
kubectl -n argocd patch application baukasten --type merge --patch-file $patch | Out-Host; Pruefe "Application anpassen"
Remove-Item $patch -ErrorAction SilentlyContinue
kubectl -n argocd annotate application baukasten argocd.argoproj.io/refresh=normal --overwrite | Out-Null

Schritt "Auf Argo CD warten (Migration, dann neue Pods)"
$ende = (Get-Date).AddMinutes(10)
do {
    Start-Sleep -Seconds 5
    $stand = kubectl -n argocd get application baukasten -o jsonpath='{.status.sync.status}/{.status.health.status}/{.status.operationState.phase}'
    $bild = kubectl -n baukasten-gitops get deploy baukasten -o jsonpath='{.spec.template.spec.containers[0].image}'
    Write-Host "  $stand  $bild"
} until ((($stand -eq "Synced/Healthy/Succeeded") -and ($bild -eq $image)) -or ($stand -like "*/Failed") -or ((Get-Date) -gt $ende))
if ($bild -ne $image -or $stand -ne "Synced/Healthy/Succeeded") { throw "Ausrollen nicht fertig: $stand, Image $bild" }
kubectl -n baukasten-gitops rollout status deploy/baukasten --timeout=300s | Out-Host; Pruefe "Rollout Web"
kubectl -n baukasten-gitops rollout status deploy/baukasten-worker --timeout=300s | Out-Host; Pruefe "Rollout Worker"

Schritt "Alte Images aufräumen"
$alt = docker images baukasten --format "{{.Tag}} {{.CreatedAt}}" | Where-Object { $_ -match '^[0-9a-f]{12} ' } |
    Sort-Object { ($_ -split ' ', 2)[1] } -Descending | ForEach-Object { ($_ -split ' ')[0] } | Where-Object { $_ -ne $sha } |
    Select-Object -Skip $Behalten
foreach ($tag in $alt) { docker rmi "baukasten:$tag" 2>&1 | Out-Null; Write-Host "  entfernt baukasten:$tag" }

Write-Host ""
Write-Host "Ausgerollt: $image auf https://baukasten.localhost" -ForegroundColor Green
