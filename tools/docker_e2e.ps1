# End to end for the bverify image, from PowerShell: version, then a backup -> verify -> check -> corrupt -> detect
# cycle. Needs Docker. Usage: .\tools\docker_e2e.ps1 [-Image bverify]
#
# This drives the cycle with discrete `docker run` calls (no `sh -c`), because Windows PowerShell 5.1 mangles a
# shell script passed as one argument. It is cross-platform: it also runs under PowerShell 7 on Linux (used in CI).
# The one "destructive" step - corrupting a blob - is done on the host side, where PowerShell is reliable.
param([string]$Image = "bverify")
$ErrorActionPreference = "Continue"

function Invoke-BV([int]$Expected, [string[]]$DockerArgs) {
    docker @DockerArgs | Out-Null
    if ($LASTEXITCODE -ne $Expected) { throw "expected exit $Expected, got $LASTEXITCODE for: docker $($DockerArgs -join ' ')" }
}

$ver = (docker run --rm $Image --version | Out-String).Trim()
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

# On Linux the image's non-root user (uid 10001) must be able to write the bind-mounted store; make it world-writable.
# ($IsLinux/$IsMacOS are defined on PowerShell 7; on Windows PowerShell 5.1 they are absent and this is skipped.)
if ($IsLinux -or $IsMacOS) { & chmod -R 0777 $work }

$srcMount = "${src}:/src:ro"
$storeMount = "${store}:/store"

Invoke-BV 0 @("run", "--rm", "-v", $srcMount, "-v", $storeMount, $Image, "backup", "/src", "--store", "/store", "--id", "t")
Invoke-BV 0 @("run", "--rm", "-v", $storeMount, $Image, "verify", "t", "--store", "/store")
Invoke-BV 0 @("run", "--rm", "-v", $storeMount, $Image, "check", "--store", "/store")

# Corrupt one stored blob on the host, then the integrity check must fail (exit 1).
$blob = Get-ChildItem -Path (Join-Path $store "blobs") -Recurse -File | Select-Object -First 1
if (-not $blob) { throw "no blobs were written" }
Set-Content -NoNewline -Path $blob.FullName -Value "corrupted"
Invoke-BV 1 @("run", "--rm", "-v", $storeMount, $Image, "check", "--store", "/store")

Remove-Item -Recurse -Force $work
Write-Host "docker e2e ok"
exit 0
