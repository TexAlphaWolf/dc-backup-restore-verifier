# The real run, on the user's PC with Docker Desktop:
#   1. build the bverify image and the lab image;
#   2. run the disaster-recovery drill (seed app data incl. a SQLite DB, back it up, prove it by restoring and
#      verifying, then corrupt a blob and confirm the checks catch it);
#   3. run the measurement (fidelity, corruption detection, dedup, trap) and write docs/results.
# Usage: .\tools\run_real.ps1 [-Out docs/results]
param(
    [string]$Out = "docs/results",
    [string]$LabRuns = "lab-runs"
)
$ErrorActionPreference = "Continue"

$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")).Path
Set-Location $root
New-Item -ItemType Directory -Force -Path $Out, $LabRuns | Out-Null

Write-Host "== images =="
docker build -t bverify .
if ($LASTEXITCODE -ne 0) { Write-Host "docker build (bverify) failed"; exit 1 }
docker build -t bverify-lab -f lab/Dockerfile .
if ($LASTEXITCODE -ne 0) { Write-Host "docker build (lab) failed"; exit 1 }

Write-Host "== disaster-recovery drill (seed, back up, restore-verify, then catch a corrupted blob) =="
if (Test-Path "$LabRuns\run1") { Remove-Item -Recurse -Force "$LabRuns\run1" }
docker run --rm -e RUN=run1 -v "${root}\${LabRuns}:/out" bverify-lab 2>&1 | Out-Host
if (-not (Test-Path "$LabRuns\run1\verify-before.json")) { Write-Host "the lab run did not complete"; exit 1 }

Write-Host "== measure (fidelity, corruption detection, dedup, trap) =="
$outAbs = (Resolve-Path -LiteralPath $Out).Path
docker run --rm -v "${outAbs}:/out" bverify measure --work /tmp/bverify-work --out /out 2>&1 | Out-Host
if ($LASTEXITCODE -ne 0) { Write-Host "measure failed"; exit 1 }

$cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
[IO.File]::WriteAllText(
    (Join-Path $outAbs "machine.txt"),
    "$cpu, $ram GB RAM, $((Get-CimInstance Win32_OperatingSystem).Caption), Docker $((docker version --format '{{.Server.Version}}' 2>$null))`n"
)

$zip = "results.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $Out "*") -DestinationPath $zip
Write-Host "done: $Out (and $zip)"
