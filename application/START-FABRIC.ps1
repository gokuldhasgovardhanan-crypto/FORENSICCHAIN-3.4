$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (Get-Command py -ErrorAction SilentlyContinue) {$python = "py"} else {$python = "python"}
& $python scripts/local_env.py
if ($LASTEXITCODE -ne 0) {throw "Cannot prepare environment"}
if (-not (Select-String -Quiet -Path .env -Pattern '^FC2_GATEWAY_TOKEN=.{32,}$')) {
  if (Select-String -Quiet -Path .env -Pattern '^FC2_GATEWAY_TOKEN=') {throw "Set a random gateway token of at least 32 characters in .env."}
  $token = & $python -c "import secrets;print(secrets.token_urlsafe(40))"
  Add-Content -Encoding ascii -Path .env -Value "`nFC2_GATEWAY_TOKEN=$token"
}
$composeArgs = @("compose","-p","fc24lab","-f","docker-compose.yml","-f","docker-compose.fabric.yml")
docker @composeArgs up -d --build --wait
if ($LASTEXITCODE -ne 0) {throw "Fabric network start failed. See docs/FABRIC.md."}
docker @composeArgs --profile demo run --rm seed
if ($LASTEXITCODE -ne 0) {throw "Demo seeding failed"}
Write-Host "Sign in as officer@forensicchain.invalid with FC2_DEMO_SEED_PASSWORD from .env."
Start-Process 'http://127.0.0.1:8000/'
