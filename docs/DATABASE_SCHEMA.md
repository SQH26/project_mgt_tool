# Database Schema Proposal (Part 5)

This document proposes the SQLite data model for persistent Kanban state.

Goals:
- Keep MVP implementation simple.
- Support future multi-user expansion.
- Use normalized core tables with canonical board JSON.
- Preserve easy migration path for future richer querying.

## Decision summary

- Database engine: SQLite.
- One board per user for MVP (`boards.user_id` is unique).
- Canonical board state stored as JSON text in `boards.state_json`.
- Relational metadata stored in normalized tables.
- Schema versioning included in JSON payload.

## Logical model

### `users`

Purpose: identity records for authentication and ownership.

Columns:
- `id` INTEGER PRIMARY KEY
- `username` TEXT NOT NULL UNIQUE
- `password_hash` TEXT NOT NULL
- `created_at` TEXT NOT NULL (ISO-8601 timestamp)
- `updated_at` TEXT NOT NULL (ISO-8601 timestamp)

Notes:
- Even with hardcoded MVP credentials, DB is ready for future user expansion.
- For MVP bootstrap, one row is seeded for `user`.

### `boards`

Purpose: per-user board container and canonical board state.

Columns:
- `id` INTEGER PRIMARY KEY
- `user_id` INTEGER NOT NULL UNIQUE REFERENCES `users(id)` ON DELETE CASCADE
- `name` TEXT NOT NULL DEFAULT 'Default Board'
- `state_json` TEXT NOT NULL
- `state_schema_version` INTEGER NOT NULL DEFAULT 1
- `created_at` TEXT NOT NULL (ISO-8601 timestamp)
- `updated_at` TEXT NOT NULL (ISO-8601 timestamp)

Notes:
- `state_json` is the source of truth for board columns/cards.
- `state_schema_version` supports safe JSON shape evolution.
- `updated_at` supports optimistic update checks later if needed.

### `chat_messages` (planned for Part 9/10)

Purpose: persist chat history associated with a user/board.

Columns:
- `id` INTEGER PRIMARY KEY
- `user_id` INTEGER NOT NULL REFERENCES `users(id)` ON DELETE CASCADE
- `board_id` INTEGER NOT NULL REFERENCES `boards(id)` ON DELETE CASCADE
- `role` TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system'))
- `content` TEXT NOT NULL
- `meta_json` TEXT NULL
- `created_at` TEXT NOT NULL (ISO-8601 timestamp)

Notes:
- `meta_json` can store model/tool metadata and trace IDs.
- This table is included in schema plan now but only used in AI milestones.

## Canonical board JSON contract (`boards.state_json`)

Stored JSON shape (version 1):

```json
{
  "schema_version": 1,
  "columns": [
    {
      "id": "col-backlog",
      "title": "Backlog",
      "cardIds": ["card-1", "card-2"]
    }
  ],
  "cards": {
    "card-1": {
      "id": "card-1",
      "title": "Card title",
      "details": "Card details"
    }
  }
}
```

Validation rules for API layer (Part 6):
- `schema_version` must match supported version.
- Every `cardIds[]` entry must exist in `cards`.
- Every `cards` key must match `cards[key].id`.
- Card IDs should not appear in multiple columns.

## SQL DDL (proposal)

```sql
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS boards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE,
  name TEXT NOT NULL DEFAULT 'Default Board',
  state_json TEXT NOT NULL,
  state_schema_version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  board_id INTEGER NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
  content TEXT NOT NULL,
  meta_json TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (board_id) REFERENCES boards(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chat_messages_board_created_at
  ON chat_messages (board_id, created_at);
```

## Initialization and migration strategy

### Initialization (Part 6 startup behavior)

On backend startup:
1. Ensure DB directory exists.
2. Open SQLite connection.
3. Execute `CREATE TABLE IF NOT EXISTS` statements.
4. Seed default user row for `user` if missing.
5. Seed one default board row for that user if missing, using current frontend initial board JSON.

### Migration approach (simple and deterministic)

- Add a `schema_migrations` table:
  - `version` INTEGER PRIMARY KEY
  - `applied_at` TEXT NOT NULL
- Keep SQL migration files in order (for example: `backend/migrations/001_init.sql`, `002_...sql`).
- On startup, apply unapplied migrations in version order inside a transaction.
- Fail fast on migration errors; do not partially apply.

## Why this shape

- Keeps write/read operations simple for MVP board operations.
- Preserves normalized ownership/identity records for future features.
- JSON board state aligns with frontend's current object model.
- Avoids premature normalization of cards/columns while still enabling future migration if needed.

## Open questions for sign-off

1. Confirm we should store the default user with a hashed password now, even though login remains hardcoded in Part 4.
2. Confirm `chat_messages` table should be created in Part 6 migrations, even if unused until Part 9.
3. Confirm we should store timestamps as UTC ISO-8601 text (current proposal) rather than unix integers.
