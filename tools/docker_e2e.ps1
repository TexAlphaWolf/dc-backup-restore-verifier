# End to end for the bverify image, from PowerShell: version, then a backup -> verify -> check -> corrupt -> detect
# cycle. Needs Docker. Usage: .\tools\docker_e2e.ps1 [-Image bverify]
#
# This drives the cycle with discrete `docker run` calls (no `sh -c`), because Windows PowerShell 5.1 mangles a
# shell script passed as one argument. It is cross-platform: it also runs under PowerShell 7 on Linux (used in CI).
# On Linux the container runs as the host user (--user), so the bind-mounted store is writable by the container and
# the host can corrupt a blob afterwards; on Windows Docker Desktop maps the mount writable regardless.
param([string]$Image = "bverify")
$ErrorActionPreference = "Continue"

$runPrefix = @("run", "--rm")
if ($IsLinux -or $IsMacOS) { $runPrefix += @("--user", "$((& id -u).Trim()):$((& id -g).Trim())") }

function Invoke-BV([int]$Expected, [string[]]$Rest) {
    docker @runPrefix @Rest | Out-Null
    if ($LASTEXITCODE -ne $Expected) { throw "expected exit $Expected, got $LASTEXITCODE for: docker $(($runPrefix + $Rest) -join ' ')" }
}

$ver = (docker @runPrefix $Image --version | Out-String).Trim()
if ($ver -ne "bverify 1.0.0") { throw "bad version: $ver" }

# A temp working area, resolved the same way on Windows and Linux (the repo path itself has spaces Docker dislikes).
$work = Join-Path ([System.IO.Path]::GetTempPath()) "bverify-e2e"
if (Test-Path $work) { Remove-Item -Recurse -Force $work }
$src = Join-Path $work "src"
$sub = Join-Path $src "sub"
$store = Join-Path $work "store"
New-Item -ItemType Directory -Force -Path $sub, $store | Out-Null
Set-Content -NoNewline -Path (Join-Path $src "a.txt") -Value "alpha"
Set-Content -NoNewline -Path (Join-Path $sub "b.txt") -Value "beta"

$srcMount = "${src}:/src:ro"
$storeMount = "${store}:/store"

Invoke-BV 0 @("-v", $srcMount, "-v", $storeMount, $Image, "backup", "/src", "--store", "/store", "--id", "t")
Invoke-BV 0 @("-v", $storeMount, $Image, "verify", "t", "--store", "/store")
Invoke-BV 0 @("-v", $storeMount, $Image, "check", "--store", "/store")

# Corrupt one stored blob on the host, then the integrity check must fail (exit 1).
$blob = Get-ChildItem -Path (Join-Path $store "blobs") -Recurse -File | Select-Object -First 1
if (-not $blob) { throw "no blobs were written" }
Set-Content -NoNewline -Path $blob.FullName -Value "corrupted"
Invoke-BV 1 @("-v", $storeMount, $Image, "check", "--store", "/store")

Remove-Item -Recurse -Force $work
Write-Host "docker e2e ok"
exit 0
