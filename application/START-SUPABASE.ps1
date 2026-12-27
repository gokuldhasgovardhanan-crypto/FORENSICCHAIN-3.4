$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .env.archive)) { Copy-Item .env.archive.example .env.archive }
if (-not (Test-Path .env.supabase)) {
    Copy-Item .env.supabase.example .env.supabase
    Write-Host "Created .env.supabase. Follow README.md before continuing."
}
if (Select-String -Quiet -Pattern 'REPLACE' -Path .env.supabase) {
    throw 'Complete the private .env.supabase settings before starting.'
}
docker compose -f compose.supabase.yaml up --build -d --wait
if ($LASTEXITCODE -ne 0) { throw 'Check Docker, connection grants and TLS settings. Keep credentials private.' }
Start-Process 'http://127.0.0.1:8100/'
