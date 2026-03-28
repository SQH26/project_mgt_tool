$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")

Set-Location $ProjectRoot
docker compose up --build -d

Write-Host "App started. Checking endpoints..."
$ok = $false
for ($i = 0; $i -lt 20; $i++) {
  try {
    Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" | Out-Null
    $ok = $true
    break
  } catch {
    Start-Sleep -Seconds 1
  }
}

if (-not $ok) {
  throw "Service did not become ready in time."
}

Invoke-WebRequest -Uri "http://127.0.0.1:8000/" | Out-Null
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health"
Write-Host "Done. Open http://127.0.0.1:8000"
