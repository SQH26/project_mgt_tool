import hashlib
import json
import os
import sqlite3
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib import error, request

from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError, model_validator


SESSION_COOKIE_NAME = "pm_session"
SESSION_COOKIE_VALUE = "authenticated"
VALID_USERNAME = "user"
VALID_PASSWORD = "password"
SUPPORTED_SCHEMA_VERSION = 1
DEFAULT_DB_PATH = "/app/data/pm.db"
OPENROUTER_MODEL = "openai/gpt-oss-120b"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

DEFAULT_BOARD_STATE = {
    "schema_version": 1,
    "columns": [
        {"id": "col-backlog", "title": "Backlog", "cardIds": ["card-1", "card-2"]},
        {"id": "col-discovery", "title": "Discovery", "cardIds": ["card-3"]},
        {"id": "col-progress", "title": "In Progress", "cardIds": ["card-4", "card-5"]},
        {"id": "col-review", "title": "Review", "cardIds": ["card-6"]},
        {"id": "col-done", "title": "Done", "cardIds": ["card-7", "card-8"]},
    ],
    "cards": {
        "card-1": {
            "id": "card-1",
            "title": "Align roadmap themes",
            "details": "Draft quarterly themes with impact statements and metrics.",
        },
        "card-2": {
            "id": "card-2",
            "title": "Gather customer signals",
            "details": "Review support tags, sales notes, and churn feedback.",
        },
        "card-3": {
            "id": "card-3",
            "title": "Prototype analytics view",
            "details": "Sketch initial dashboard layout and key drill-downs.",
        },
        "card-4": {
            "id": "card-4",
            "title": "Refine status language",
            "details": "Standardize column labels and tone across the board.",
        },
        "card-5": {
            "id": "card-5",
            "title": "Design card layout",
            "details": "Add hierarchy and spacing for scanning dense lists.",
        },
        "card-6": {
            "id": "card-6",
            "title": "QA micro-interactions",
            "details": "Verify hover, focus, and loading states.",
        },
        "card-7": {
            "id": "card-7",
            "title": "Ship marketing page",
            "details": "Final copy approved and asset pack delivered.",
        },
        "card-8": {
            "id": "card-8",
            "title": "Close onboarding sprint",
            "details": "Document release notes and share internally.",
        },
    },
}


class LoginRequest(BaseModel):
    username: str
    password: str


class CardPayload(BaseModel):
    id: str
    title: str
    details: str


class ColumnPayload(BaseModel):
    id: str
    title: str
    cardIds: list[str]


class BoardPayload(BaseModel):
    schema_version: int
    columns: list[ColumnPayload]
    cards: dict[str, CardPayload]


class AIChatRequest(BaseModel):
    message: str


class StructuredAIOutput(BaseModel):
    assistant_message: str
    should_update_board: bool
    updated_board: BoardPayload | None
    reasoning_summary: str | None = None

    @model_validator(mode="after")
    def validate_update_flag(self) -> "StructuredAIOutput":
        if self.should_update_board and self.updated_board is None:
            raise ValueError("updated_board is required when should_update_board is true")
        return self


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def db_path() -> Path:
    return Path(os.getenv("PM_DB_PATH", DEFAULT_DB_PATH))


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(db_path())
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db() -> None:
    database_path = db_path()
    database_path.parent.mkdir(parents=True, exist_ok=True)
    now = utc_now()
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
              version INTEGER PRIMARY KEY,
              applied_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              username TEXT NOT NULL UNIQUE,
              password_hash TEXT NOT NULL,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS boards (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL UNIQUE,
              name TEXT NOT NULL DEFAULT 'Default Board',
              state_json TEXT NOT NULL,
              state_schema_version INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        connection.execute(
            """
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
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_chat_messages_board_created_at
              ON chat_messages (board_id, created_at)
            """
        )
        connection.execute(
            """
            INSERT OR IGNORE INTO schema_migrations (version, applied_at)
            VALUES (1, ?)
            """,
            (now,),
        )

        password_hash = hashlib.sha256(VALID_PASSWORD.encode("utf-8")).hexdigest()
        connection.execute(
            """
            INSERT OR IGNORE INTO users (username, password_hash, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (VALID_USERNAME, password_hash, now, now),
        )

        user_row = connection.execute(
            "SELECT id FROM users WHERE username = ?",
            (VALID_USERNAME,),
        ).fetchone()
        if not user_row:
            raise RuntimeError("Unable to seed default user.")

        connection.execute(
            """
            INSERT OR IGNORE INTO boards
              (user_id, name, state_json, state_schema_version, created_at, updated_at)
            VALUES (?, 'Default Board', ?, ?, ?, ?)
            """,
            (
                user_row["id"],
                json.dumps(DEFAULT_BOARD_STATE),
                SUPPORTED_SCHEMA_VERSION,
                now,
                now,
            ),
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Project Management MVP Backend", lifespan=lifespan)


def require_authenticated_user(pm_session: str | None) -> str:
    if pm_session != SESSION_COOKIE_VALUE:
        raise HTTPException(status_code=401, detail="Authentication required")
    return VALID_USERNAME


def get_user_id(connection: sqlite3.Connection, username: str) -> int:
    user_row = connection.execute(
        "SELECT id FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if not user_row:
        raise HTTPException(status_code=404, detail="User not found")
    return int(user_row["id"])


def validate_board_payload(board: BoardPayload) -> None:
    if board.schema_version != SUPPORTED_SCHEMA_VERSION:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported schema_version {board.schema_version}",
        )

    card_keys = set(board.cards.keys())
    referenced_cards: list[str] = []
    for column in board.columns:
        referenced_cards.extend(column.cardIds)

    referenced_set = set(referenced_cards)
    if len(referenced_cards) != len(referenced_set):
        raise HTTPException(status_code=422, detail="Duplicate card ID found across columns")

    missing_cards = sorted(referenced_set - card_keys)
    if missing_cards:
        raise HTTPException(
            status_code=422,
            detail=f"Column references missing card IDs: {', '.join(missing_cards)}",
        )

    unassigned_cards = sorted(card_keys - referenced_set)
    if unassigned_cards:
        raise HTTPException(
            status_code=422,
            detail=f"Cards not assigned to columns: {', '.join(unassigned_cards)}",
        )

    for key, card in board.cards.items():
        if key != card.id:
            raise HTTPException(
                status_code=422,
                detail=f"Card key '{key}' does not match card.id '{card.id}'",
            )


def get_board_state_for_user(username: str) -> dict[str, Any]:
    with get_connection() as connection:
        user_id = get_user_id(connection, username)
        board_row = connection.execute(
            "SELECT state_json FROM boards WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not board_row:
            raise HTTPException(status_code=404, detail="Board not found")
        return json.loads(str(board_row["state_json"]))


def save_board_state_for_user(username: str, board_state: dict[str, Any], schema_version: int) -> None:
    with get_connection() as connection:
        user_id = get_user_id(connection, username)
        updated_rows = connection.execute(
            """
            UPDATE boards
            SET state_json = ?, state_schema_version = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (json.dumps(board_state), schema_version, utc_now(), user_id),
        ).rowcount
        if updated_rows != 1:
            raise HTTPException(status_code=404, detail="Board not found")


def get_board_row_for_user(username: str) -> tuple[int, dict[str, Any]]:
    with get_connection() as connection:
        user_id = get_user_id(connection, username)
        board_row = connection.execute(
            "SELECT id, state_json FROM boards WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not board_row:
            raise HTTPException(status_code=404, detail="Board not found")
        return int(board_row["id"]), json.loads(str(board_row["state_json"]))


def get_recent_chat_history(board_id: int, limit: int = 20) -> list[dict[str, str]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT role, content
            FROM chat_messages
            WHERE board_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (board_id, limit),
        ).fetchall()
    ordered = list(reversed(rows))
    return [{"role": str(row["role"]), "content": str(row["content"])} for row in ordered]


def save_chat_message(username: str, role: str, content: str, meta_json: str | None = None) -> None:
    with get_connection() as connection:
        user_id = get_user_id(connection, username)
        board_row = connection.execute(
            "SELECT id FROM boards WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if not board_row:
            raise HTTPException(status_code=404, detail="Board not found")
        board_id = int(board_row["id"])
        connection.execute(
            """
            INSERT INTO chat_messages (user_id, board_id, role, content, meta_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, board_id, role, content, meta_json, utc_now()),
        )


def call_openrouter_chat(prompt: str) -> str:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY is not configured")

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
    }
    req = request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Project Management MVP",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=45) as response:
            raw = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8")
        raise HTTPException(status_code=502, detail=f"OpenRouter HTTP error: {detail}") from exc
    except error.URLError as exc:
        raise HTTPException(status_code=502, detail=f"OpenRouter connection error: {exc.reason}") from exc

    parsed = json.loads(raw)
    choices = parsed.get("choices", [])
    if not choices:
        raise HTTPException(status_code=502, detail="OpenRouter response missing choices")
    message = choices[0].get("message", {})
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(status_code=502, detail="OpenRouter response missing content")
    return content.strip()


def call_openrouter_structured(
    board_state: dict[str, Any],
    user_message: str,
    conversation_history: list[dict[str, str]],
) -> dict[str, Any]:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY is not configured")

    response_schema = {
        "name": "kanban_assistant_response",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "assistant_message": {"type": "string"},
                "should_update_board": {"type": "boolean"},
                "updated_board": {
                    "anyOf": [
                        {"type": "null"},
                        {
                            "type": "object",
                            "properties": {
                                "schema_version": {"type": "integer"},
                                "columns": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "id": {"type": "string"},
                                            "title": {"type": "string"},
                                            "cardIds": {
                                                "type": "array",
                                                "items": {"type": "string"},
                                            },
                                        },
                                        "required": ["id", "title", "cardIds"],
                                        "additionalProperties": False,
                                    },
                                },
                                "cards": {
                                    "type": "object",
                                    "additionalProperties": {
                                        "type": "object",
                                        "properties": {
                                            "id": {"type": "string"},
                                            "title": {"type": "string"},
                                            "details": {"type": "string"},
                                        },
                                        "required": ["id", "title", "details"],
                                        "additionalProperties": False,
                                    },
                                },
                            },
                            "required": ["schema_version", "columns", "cards"],
                            "additionalProperties": False,
                        },
                    ]
                },
                "reasoning_summary": {"type": ["string", "null"]},
            },
            "required": [
                "assistant_message",
                "should_update_board",
                "updated_board",
                "reasoning_summary",
            ],
            "additionalProperties": False,
        },
    }
    prompt_payload = {
        "board_state": board_state,
        "conversation_history": conversation_history,
        "user_message": user_message,
    }
    messages = [
        {
            "role": "system",
            "content": (
                "You are a Kanban assistant. Return valid JSON only. "
                "Use should_update_board=true only if you return a fully valid updated_board."
            ),
        },
        {
            "role": "user",
            "content": json.dumps(prompt_payload),
        },
    ]
    payload = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "response_format": {"type": "json_schema", "json_schema": response_schema},
    }

    req = request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Project Management MVP",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=60) as response:
            raw = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8")
        raise HTTPException(status_code=502, detail=f"OpenRouter HTTP error: {detail}") from exc
    except error.URLError as exc:
        raise HTTPException(status_code=502, detail=f"OpenRouter connection error: {exc.reason}") from exc

    parsed = json.loads(raw)
    choices = parsed.get("choices", [])
    if not choices:
        raise HTTPException(status_code=502, detail="OpenRouter response missing choices")
    message = choices[0].get("message", {})
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(status_code=502, detail="OpenRouter structured response missing content")
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="OpenRouter returned invalid JSON") from exc


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "pm-backend"}


@app.get("/api/session")
def session(pm_session: str | None = Cookie(default=None)) -> dict[str, bool]:
    return {"authenticated": pm_session == SESSION_COOKIE_VALUE}


@app.post("/api/login")
def login(payload: LoginRequest, response: Response) -> dict[str, bool]:
    if payload.username != VALID_USERNAME or payload.password != VALID_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=SESSION_COOKIE_VALUE,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 8,
    )
    return {"authenticated": True}


@app.post("/api/logout")
def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(key=SESSION_COOKIE_NAME)
    return {"authenticated": False}


@app.get("/api/board")
def get_board(pm_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    username = require_authenticated_user(pm_session)
    return get_board_state_for_user(username)


@app.put("/api/board")
def put_board(payload: BoardPayload, pm_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    username = require_authenticated_user(pm_session)
    validate_board_payload(payload)
    board_state = payload.model_dump()
    save_board_state_for_user(username, board_state, payload.schema_version)
    return board_state


@app.get("/api/ai/test")
def ai_connectivity_test(pm_session: str | None = Cookie(default=None)) -> dict[str, str]:
    require_authenticated_user(pm_session)
    prompt = "What is 2+2? Reply with just the answer."
    response = call_openrouter_chat(prompt)
    return {
        "model": OPENROUTER_MODEL,
        "prompt": prompt,
        "response": response,
    }


@app.post("/api/ai/chat")
def ai_chat(payload: AIChatRequest, pm_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    username = require_authenticated_user(pm_session)
    board_id, board_state = get_board_row_for_user(username)
    history = get_recent_chat_history(board_id)

    save_chat_message(username, "user", payload.message)
    raw_output = call_openrouter_structured(
        board_state=board_state,
        user_message=payload.message,
        conversation_history=history,
    )

    try:
        structured = StructuredAIOutput.model_validate(raw_output)
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Invalid structured output from model: {exc.errors()}",
        ) from exc

    updated_board: dict[str, Any] | None = None
    board_updated = False
    update_rejected = False
    if structured.should_update_board and structured.updated_board is not None:
        candidate_board = structured.updated_board.model_dump()
        try:
            validate_board_payload(structured.updated_board)
            save_board_state_for_user(
                username,
                candidate_board,
                structured.updated_board.schema_version,
            )
            updated_board = candidate_board
            board_updated = True
        except HTTPException:
            update_rejected = True

    assistant_meta = json.dumps(
        {"board_updated": board_updated, "update_rejected": update_rejected}
    )
    save_chat_message(
        username,
        "assistant",
        structured.assistant_message,
        meta_json=assistant_meta,
    )

    return {
        "assistant_message": structured.assistant_message,
        "reasoning_summary": structured.reasoning_summary,
        "board_updated": board_updated,
        "update_rejected": update_rejected,
        "updated_board": updated_board,
    }


frontend_out_dir = Path("/app/frontend-out")

if frontend_out_dir.exists():
    app.mount("/", StaticFiles(directory=frontend_out_dir, html=True), name="frontend")
else:

    @app.get("/", response_class=HTMLResponse)
    def root() -> str:
        return """
        <!doctype html>
        <html lang="en">
          <head>
            <meta charset="utf-8" />
            <meta name="viewport" content="width=device-width, initial-scale=1" />
            <title>PM MVP Backend</title>
          </head>
          <body style="font-family: Arial, sans-serif; margin: 2rem;">
            <h1>Hello from FastAPI</h1>
            <p>Part 2 scaffold is running in Docker.</p>
            <p>Try <a href="/api/health">/api/health</a> for API JSON.</p>
          </body>
        </html>
        """
