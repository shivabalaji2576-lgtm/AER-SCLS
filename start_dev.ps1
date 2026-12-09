# Convenience launcher for NextGen RescueSwarm AI (Backend + Frontend)
Write-Host "Starting NextGen RescueSwarm AI Backend (port 8000) and Frontend (port 5173)..." -ForegroundColor Cyan

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
