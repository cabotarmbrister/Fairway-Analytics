# Build the standalone Windows app and zip it for a GitHub release.
# Usage (from the repository root):  .\scripts\build_windows.ps1
# Note: no $ErrorActionPreference = "Stop" - PyInstaller logs to stderr, which Windows
# PowerShell 5.1 would treat as a fatal error. Exit codes are checked explicitly instead.
Set-Location (Split-Path $PSScriptRoot -Parent)
$py = ".\.venv\Scripts\python.exe"

$version = (& $py -c "import sys; sys.path.insert(0, 'src'); import fairway_analytics as f; print(f.__version__)").Trim()
Write-Host "Running tests ..."
& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed - not building." }

Write-Host "Building Fairway Analytics $version ..."
& $py -m PyInstaller --noconfirm --clean fairway_analytics.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

New-Item -ItemType Directory -Force release | Out-Null
$zip = "release\FairwayAnalytics-$version-windows.zip"
# Antivirus or cloud-sync tools (OneDrive, Dropbox) can briefly lock freshly built
# files, so retry a few times before giving up.
$zipped = $false
for ($i = 1; $i -le 5 -and -not $zipped; $i++) {
    if (Test-Path $zip) { Remove-Item $zip }
    try {
        Compress-Archive -Path "dist\FairwayAnalytics" -DestinationPath $zip -ErrorAction Stop
        $zipped = $true
    } catch {
        Write-Host "Zip attempt $i failed ($($_.Exception.Message)); retrying in 5 seconds ..."
        Start-Sleep 5
    }
}
if (-not $zipped) { throw "Could not create $zip - close anything using the dist folder and run again." }
Write-Host ""
Write-Host "Built: dist\FairwayAnalytics\FairwayAnalytics.exe"
Write-Host "Release archive: $zip"
