# Project Delivery Plan

This document defines a step-by-step delivery plan for the Project Management MVP.

Execution rules for this plan:
- Each part is delivered as a separate PR-sized milestone.
- Scope stays minimal and focused on critical-path behavior.
- Tests target key workflows, not broad edge-case coverage in this phase.
- For any major data/API contract (schema, structured output), get user sign-off before implementation.

## Part 1: Planning and alignment

### Checklist
- [x] Expand this plan with implementation steps, tests, and success criteria for each part.
- [x] Create `frontend/AGENTS.md` to document current frontend structure and behavior.
- [x] Confirm milestone boundaries (one PR per part) and MVP constraints.
- [x] Get explicit user approval of this plan before Part 2 starts.

### Tests
- [x] N/A (documentation milestone).

### Success criteria
- [x] `docs/PLAN.md` is detailed enough for direct execution without guesswork.
- [x] `frontend/AGENTS.md` reflects current frontend code accurately.
- [x] User explicitly approves the plan.

## Part 2: Scaffolding (Docker + backend hello world)

### Checklist
- [x] Create backend app scaffold in `backend/` using FastAPI.
- [x] Add Dockerfile and container entrypoint to run backend locally in Docker.
- [x] Add cross-platform start/stop scripts in `scripts/` (Mac, Linux, Windows).
- [x] Add one static hello-world HTML response and one API hello-world endpoint.
- [x] Ensure backend can serve static content and API from the same app.
- [x] Add minimal docs for running the scaffold.

### Critical-path tests
- [x] Container builds successfully.
- [x] Starting scripts bring app up locally.
- [x] `GET /` returns hello-world HTML.
- [x] `GET /api/health` (or equivalent) returns success JSON.
- [x] Stop scripts shut services down cleanly.

### Success criteria
- [x] A new developer can run one command path and see HTML + API working in Docker.
- [x] Backend scaffold is ready for frontend static serving next.

## Part 3: Add frontend static build + serving

### Checklist
- [x] Build frontend app in Docker flow.
- [x] Configure FastAPI to serve built frontend assets at `/`.
- [x] Ensure Kanban demo renders from backend-served frontend build.
- [x] Keep local developer flow simple and documented.

### Critical-path tests
- [x] Frontend build completes in container.
- [x] Visiting `/` shows Kanban UI with expected columns.
- [x] Existing frontend unit tests still pass.
- [x] A basic end-to-end smoke test passes against served app.

### Success criteria
- [x] Frontend is served by FastAPI in Docker, replacing hello-world page.
- [x] Kanban demo is reachable and functional at root route.

## Part 4: Fake sign-in experience (MVP auth)

### Checklist
- [x] Add login screen at entry when user is not authenticated.
- [x] Validate hardcoded credentials: `user` / `password`.
- [x] Add logout control to return to signed-out state.
- [x] Implement simple MVP session mechanism and enforce it in backend routes used by app.
- [x] Keep UX minimal and clear.

### Critical-path tests
- [x] Unauthenticated user sees login instead of board.
- [x] Valid credentials allow access.
- [x] Invalid credentials show error and deny access.
- [x] Logout ends session and blocks board access again.

### Success criteria
- [x] Auth gate works end-to-end for MVP flow.
- [x] Session behavior is simple, deterministic, and easy to replace later.

## Part 5: Database modeling (normalized + JSON)

### Checklist
- [x] Propose and document schema in `docs/` for user/board persistence.
- [x] Use normalized core tables with JSON payload where appropriate.
- [x] Define migration/initialization strategy for SQLite database creation.
- [x] Get user sign-off on schema before implementing Part 6 APIs.

### Proposed schema direction (for sign-off)
- [x] `users` table: identity records (supports future multi-user).
- [x] `boards` table: one board per user for MVP (`user_id` unique), metadata columns, plus `state_json` column storing canonical board state JSON.
- [x] `chat_messages` table (planned for AI parts): normalized message metadata with optional JSON payload for tool/model metadata.
- [x] Keep JSON schema versioned inside stored JSON payload for forward compatibility.

### Critical-path tests
- [x] N/A implementation tests in this part (design + docs only).

### Success criteria
- [x] Schema design is documented, reviewed, and approved.
- [x] API implementation can proceed without unresolved data-model questions.

## Part 6: Backend Kanban APIs

### Checklist
- [x] Implement DB initialization on startup if SQLite file does not exist.
- [x] Add API routes to fetch and update Kanban board for authenticated user.
- [x] Validate payload shape and reject invalid updates.
- [x] Ensure data round-trip integrity between API and SQLite JSON state.
- [x] Add backend unit tests for service and route logic.

### Critical-path tests
- [x] DB auto-creates on first run.
- [x] `GET board` returns persisted board for logged-in user.
- [x] `PUT/PATCH board` updates persist and are reflected by subsequent reads.
- [x] Unauthorized requests are rejected.

### Success criteria
- [x] Backend persists Kanban state reliably for MVP user flow.
- [x] API contract is stable for frontend integration.

## Part 7: Frontend + backend integration

### Checklist
- [x] Replace frontend local in-memory board state initialization with API-backed loading.
- [x] Persist user actions (rename/move/add/delete) through backend API.
- [x] Handle loading/error states minimally but clearly.
- [x] Keep UI behavior close to current demo while using real persistence.

### Critical-path tests
- [x] Reloading page preserves prior board changes.
- [x] Core board actions still work with backend persistence.
- [x] Integration/e2e test validates save then reload flow.

### Success criteria
- [x] App behaves as a persistent Kanban board.
- [x] No dependency on hardcoded frontend data for runtime board state.

## Part 8: AI connectivity (OpenRouter)

### Checklist
- [x] Add backend AI client integration via OpenRouter using `.env` key.
- [x] Configure model: `openai/gpt-oss-120b`.
- [x] Add a simple backend test endpoint or service path for AI connectivity check.
- [x] Keep prompt and response handling minimal for this stage.

### Critical-path tests
- [x] Connectivity check prompt (`2+2`) returns a valid model response.
- [x] Missing API key is handled with clear error response.

### Success criteria
- [x] Backend can successfully call OpenRouter model from local environment.

## Part 9: Structured AI board updates

### Checklist
- [x] Send board JSON + user question + relevant conversation history in AI request.
- [x] Enforce structured output response contract in backend.
- [x] Parse/validate AI output and optionally apply returned board update.
- [x] Persist any accepted board update through existing persistence layer.
- [x] Add focused tests for parse/validate/apply behavior.
- [x] Get user sign-off on response schema before implementation.

### Proposed structured output schema (for sign-off)
- [ ] Top-level object:
  - `assistant_message`: string (required)
  - `should_update_board`: boolean (required)
  - `updated_board`: object or null (required; must be non-null if `should_update_board=true`)
  - `reasoning_summary`: string (optional, short non-sensitive explanation)
- [ ] `updated_board` shape:
  - `columns`: array of `{ id, title, cardIds[] }`
  - `cards`: object map `{ [cardId]: { id, title, details } }`
  - `schema_version`: number
- [ ] Backend rule:
  - Apply board update only if schema validates and references are consistent.
  - Otherwise ignore update and return `assistant_message` only.

### Critical-path tests
- [x] Valid structured response with update modifies persisted board.
- [x] Valid structured response without update leaves board unchanged.
- [x] Invalid structured response is safely rejected without data corruption.

### Success criteria
- [x] AI can safely return conversational text and optional board updates.
- [x] Backend applies updates only when contract validation passes.

## Part 10: Sidebar AI chat UX + live board updates

### Checklist
- [x] Add sidebar chat UI to frontend with message history.
- [x] Send user prompts to backend AI route.
- [x] Render assistant responses in chat stream.
- [x] If backend returns board update, refresh board state immediately.
- [x] Keep layout visually polished and consistent with app design tokens.

### Critical-path tests
- [x] User can send/receive chat messages in sidebar.
- [x] AI-triggered board update appears in board without manual reload.
- [x] Chat flow handles API errors gracefully (non-blocking UI).

### Success criteria
- [x] Sidebar AI experience is usable end-to-end.
- [x] AI can update Kanban through structured backend contract in live UI.