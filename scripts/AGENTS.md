## Scripts Overview

This folder contains start/stop scripts for local Docker workflows:

- `start-mac.sh` / `stop-mac.sh`
- `start-linux.sh` / `stop-linux.sh`
- `start-windows.ps1` / `stop-windows.ps1`

All start scripts run `docker compose up --build -d` from the project root,
then verify app endpoints. All stop scripts run `docker compose down`.