# End to end for the bverify image, from PowerShell: version, then a backup -> verify -> check -> corrupt -> detect
# cycle. Needs Docker Desktop. Usage: .\tools\docker_e2e.ps1 [-Image bverify]
#
# This drives the cycle with discrete `docker run` calls (no `sh -c`), because Windows PowerShell 5.1 mangles a
# shell script passed as one argument (spaces and embedded quotes). The one "destructive" step - corrupting a blob -
# is done on the host side, where PowerShell is reliable.
param([string]$Image = "bverify")
$ErrorActionPreference = "Continue"

function Invoke-BV([int]$Expected, [string[]]$DockerArgs) {
    docker @DockerArgs | Out-Null
    if ($LASTEXITCODE -ne $Expected) { throw "expected exit $Expected, got $LASTEXITCODE for: docker $($DockerArgs -join ' ')" }
}

$ver = (docker run --rm $Image --version | Out-String).Trim()
if ($ver -ne "bverify 1.0.0") { throw "bad version: $ver" }

# A space-free working area (the repo path has spaces, which Docker volume mounts dislike).
$work = Join-Path $env:TEMP "bverify-e2e"
if (Test-Path $work) { Remove-Item -Recurse -Force $work }
New-Item -ItemType Directory -Force -Path "$work\src\sub", "$work\store" | Out-Null
Set-Content -NoNewline -Path "$work\src\a.txt" -Value "alpha"
Set-Content -NoNewline -Path "$work\src\sub\b.txt" -Value "beta"

$srcMount = "${work}\src:/src:ro"
$storeMount = "${work}\store:/store"

Invoke-BV 0 @("run", "--rm", "-v", $srcMount, "-v", $storeMount, $Image, "backup", "/src", "--store", "/store", "--id", "t")
Invoke-BV 0 @("run", "--rm", "-v", $storeMount, $Image, "verify", "t", "--store", "/store")
Invoke-BV 0 @("run", "--rm", "-v", $storeMount, $Image, "check", "--store", "/store")

# Corrupt one stored blob on the host, then the integrity check must fail (exit 1).
$blob = Get-ChildItem -Path "$work\store\blobs" -Recurse -File | Select-Object -First 1
if (-not $blob) { throw "no blobs were written" }
Set-Content -NoNewline -Path $blob.FullName -Value "corrupted"
Invoke-BV 1 @("run", "--rm", "-v", $storeMount, $Image, "check", "--store", "/store")

Remove-Item -Recurse -Force $work
Write-Host "docker e2e ok"
exit 0
