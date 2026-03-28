## Backend Overview

Current backend serves the exported frontend with FastAPI.

- Runtime entrypoint: `backend/app/main.py`
- Frontend serving:
  - If `/app/frontend-out` exists, FastAPI serves static exported frontend at `/`
  - Otherwise it falls back to a minimal hello-world HTML page
- API route: `GET /api/health` returns JSON health status
- Auth routes:
  - `GET /api/session` checks cookie-backed session state
  - `POST /api/login` validates hardcoded `user` / `password` and sets cookie
  - `POST /api/logout` clears the auth cookie
- Board routes:
  - `GET /api/board` returns the authenticated user's board JSON
  - `PUT /api/board` validates and persists board JSON updates
- AI connectivity route:
  - `GET /api/ai/test` runs a simple OpenRouter prompt (`2+2`) for connectivity checks
- Structured AI chat route:
  - `POST /api/ai/chat` sends board JSON + conversation history + user message to OpenRouter
  - Expects structured output with assistant response and optional board update
  - Applies board updates only when schema validation passes
- SQLite persistence:
  - DB file path is configurable with `PM_DB_PATH` (defaults to `/app/data/pm.db`)
  - On startup, schema is initialized and default user/board are seeded if missing
- OpenRouter:
  - Uses `OPENROUTER_API_KEY` from environment
  - Uses model `openai/gpt-oss-120b`
- Dependencies and project metadata: `backend/pyproject.toml`

This is still minimal and is the base for auth, database, and AI milestones.