# Frontend Overview (Current State)

This document describes the existing frontend implementation in `frontend/`.

## Stack

- Next.js App Router (`src/app`)
- React + TypeScript
- Tailwind CSS v4 for styling
- `@dnd-kit` for drag-and-drop behavior
- Vitest + Testing Library for unit/component tests
- Playwright for end-to-end tests

## Entry points

- `src/app/page.tsx`: renders `KanbanBoard` as the home page.
- `src/app/layout.tsx`: app shell, global fonts, metadata.
- `src/app/globals.css`: design tokens and global styles.

## Core domain model

`src/lib/kanban.ts` defines:
- `Card`, `Column`, `BoardData` types.
- `initialData` (in-memory starter board with 5 columns).
- `moveCard(columns, activeId, overId)` for intra-column and cross-column drag/drop moves.
- `createId(prefix)` for client-side card IDs.

## Main UI components

- `src/components/KanbanBoard.tsx`
  - Holds board state in local component state (`useState`).
  - Configures DnD sensors/context.
  - Handles:
    - drag start/end
    - column rename
    - add card
    - delete card
  - Renders board header and five-column grid.
- `src/components/KanbanColumn.tsx`
  - Droppable column area.
  - Editable column title input.
  - Sortable card list.
  - Empty-state drop target message.
  - Includes `NewCardForm`.
- `src/components/KanbanCard.tsx`
  - Sortable card item with title/details.
  - Remove button per card.
- `src/components/KanbanCardPreview.tsx`
  - Drag overlay card preview.
- `src/components/NewCardForm.tsx`
  - Expandable add-card form with title/details fields.
- `src/components/AiSidebar.tsx`
  - Sidebar chat widget with message history.
  - Sends prompts to `POST /api/ai/chat`.
  - Renders assistant replies and status metadata.
  - Dispatches `pm:board-refresh` event when AI indicates board update.

## Behavior summary

- Single-board Kanban demo.
- Board is loaded from backend `GET /api/board` after login.
- User must log in first through `AuthGate` before board access.
- User can rename columns inline.
- User can drag cards:
  - within a column (reorder)
  - across columns
  - onto column container (append to end)
- User can add and remove cards.
- User board edits persist through backend `PUT /api/board`.
- Authentication is handled by backend session endpoints (`/api/session`, `/api/login`, `/api/logout`).
- AI chat is available in the sidebar and uses backend `POST /api/ai/chat`.
- When AI returns `board_updated=true`, frontend refreshes board state without manual reload.

## Test coverage (current)

- Unit logic tests:
  - `src/lib/kanban.test.ts` covers key `moveCard` scenarios.
- Component tests:
  - `src/components/KanbanBoard.test.tsx` covers render, rename, add, remove flows.
  - `src/components/AuthGate.test.tsx` covers unauthenticated/login/invalid/logout flows.
  - `src/components/AiSidebar.test.tsx` covers send/receive, update event dispatch, and error handling.
- E2E tests:
  - `tests/kanban.spec.ts` covers login + page load, add card, drag card, reload persistence, and AI sidebar board-refresh flow.

## NPM scripts

- `npm run dev`: start Next.js dev server.
- `npm run build`: production build.
- `npm run start`: serve production build.
- `npm run lint`: ESLint.
- `npm run test:unit`: run Vitest.
- `npm run test:e2e`: run Playwright tests.
- `npm run test:all`: run unit + e2e.

## Notes for future milestones

- Frontend now uses backend board APIs for runtime state.
- Existing UX for rename/drag/add/remove is preserved on top of persisted data.
- Tests should continue to focus on critical-path user behavior first.
