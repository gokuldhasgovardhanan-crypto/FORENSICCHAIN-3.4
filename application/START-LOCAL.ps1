param([switch] $NoDemo)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Install and start Docker Desktop first." }
if (Get-Command py -ErrorAction SilentlyContinue) { py -3 scripts/local_env.py }
elseif (Get-Command python -ErrorAction SilentlyContinue) { python scripts/local_env.py }
else { throw "Install Python 3 or generate a private .env as described in README.md." }
if ($LASTEXITCODE -ne 0) { throw "Could not create environment." }
docker compose up --build -d
if ($LASTEXITCODE -ne 0) { throw "Compose could not start. Confirm Docker Desktop is running." }
if (-not $NoDemo) {
    docker compose --profile demo run --rm seed
    if ($LASTEXITCODE -ne 0) { throw "Seeding failed. Run docker compose ps and check the backend health." }
    Write-Host "Use officer@forensicchain.invalid and FC2_DEMO_SEED_PASSWORD from your private .env."
}
Start-Process 'http://127.0.0.1:8000/'
