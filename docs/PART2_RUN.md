# Part 2 Run Instructions

## Prerequisite

- Docker Desktop (or Docker Engine + Compose plugin) installed and running.

## Start app

- macOS: `./scripts/start-mac.sh`
- Linux: `./scripts/start-linux.sh`
- Windows PowerShell: `.\scripts\start-windows.ps1`

## Verify

- Open `http://127.0.0.1:8000/` for the app UI (login screen in Part 4).
- Open `http://127.0.0.1:8000/api/health` for API JSON.
- Log in with `user` / `password` to access the board.

## Stop app

- macOS: `./scripts/stop-mac.sh`
- Linux: `./scripts/stop-linux.sh`
- Windows PowerShell: `.\scripts\stop-windows.ps1`
