# Create the virtual environment and install everything needed for development.
# Usage (PowerShell, from the repository root):  .\scripts\setup_dev.ps1
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment in .venv ..."
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create .venv - is Python 3.10+ installed and on PATH?" }
}
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements-dev.txt
if ($LASTEXITCODE -ne 0) { throw "Installing requirements failed." }

# SQLAlchemy's optional compiled speed-ups are unsigned DLLs, which Windows
# Smart App Control can block ("An Application Control policy has blocked this
# file"). The pure-Python build is functionally identical and plenty fast here.
& $py -c "import sqlalchemy" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Reinstalling SQLAlchemy without compiled extensions ..."
    $env:DISABLE_SQLALCHEMY_CEXT = "1"
    & $py -m pip install --force-reinstall --no-deps --no-binary sqlalchemy "SQLAlchemy==$(& $py -m pip show sqlalchemy | Select-String '^Version: ' | ForEach-Object { $_.Line.Split(' ')[1] })"
}
Write-Host ""
Write-Host "Done. Launch the app with:  .\scripts\run.ps1"
