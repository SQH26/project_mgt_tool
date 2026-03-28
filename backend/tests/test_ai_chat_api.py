from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app


def login(client: TestClient) -> None:
    response = client.post(
        "/api/login",
        json={"username": "user", "password": "password"},
    )
    assert response.status_code == 200


def test_ai_chat_applies_valid_board_update(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test-ai-chat.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    captured: dict[str, Any] = {}

    def fake_structured_call(
        board_state: dict[str, Any],
        user_message: str,
        conversation_history: list[dict[str, str]],
    ) -> dict[str, Any]:
        captured["history"] = conversation_history
        next_board = dict(board_state)
        next_columns = [dict(column) for column in board_state["columns"]]
        next_columns[0]["title"] = "AI Updated Backlog"
        next_board["columns"] = next_columns
        return {
            "assistant_message": "Updated the backlog name.",
            "should_update_board": True,
            "updated_board": next_board,
            "reasoning_summary": "Renamed first column.",
        }

    monkeypatch.setattr(main_module, "call_openrouter_structured", fake_structured_call)

    with TestClient(app) as client:
        login(client)
        response = client.post("/api/ai/chat", json={"message": "rename backlog"})
        assert response.status_code == 200
        payload = response.json()
        assert payload["board_updated"] is True
        assert payload["update_rejected"] is False
        assert payload["updated_board"]["columns"][0]["title"] == "AI Updated Backlog"
        assert captured["history"] == []

        board = client.get("/api/board").json()
        assert board["columns"][0]["title"] == "AI Updated Backlog"


def test_ai_chat_valid_no_update_keeps_board_unchanged(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test-ai-chat-no-update.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    observed_history_sizes: list[int] = []

    def fake_structured_call(
        board_state: dict[str, Any],
        user_message: str,
        conversation_history: list[dict[str, str]],
    ) -> dict[str, Any]:
        observed_history_sizes.append(len(conversation_history))
        return {
            "assistant_message": "No board changes needed.",
            "should_update_board": False,
            "updated_board": None,
            "reasoning_summary": "Answered user directly.",
        }

    monkeypatch.setattr(main_module, "call_openrouter_structured", fake_structured_call)

    with TestClient(app) as client:
        login(client)
        first = client.get("/api/board").json()
        first_title = first["columns"][0]["title"]

        response1 = client.post("/api/ai/chat", json={"message": "just summarize"})
        assert response1.status_code == 200
        assert response1.json()["board_updated"] is False

        response2 = client.post("/api/ai/chat", json={"message": "another question"})
        assert response2.status_code == 200
        assert observed_history_sizes[0] == 0
        assert observed_history_sizes[1] >= 2

        second = client.get("/api/board").json()
        assert second["columns"][0]["title"] == first_title


def test_ai_chat_invalid_structured_output_rejected_without_corruption(
    tmp_path: Path, monkeypatch
) -> None:
    db_file = tmp_path / "pm-test-ai-chat-invalid.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    def fake_structured_call(
        board_state: dict[str, Any],
        user_message: str,
        conversation_history: list[dict[str, str]],
    ) -> dict[str, Any]:
        broken = dict(board_state)
        broken_cards = dict(board_state["cards"])
        broken_cards.pop("card-1")
        broken["cards"] = broken_cards
        return {
            "assistant_message": "Tried to update, but payload is invalid.",
            "should_update_board": True,
            "updated_board": broken,
            "reasoning_summary": "Invalid test payload.",
        }

    monkeypatch.setattr(main_module, "call_openrouter_structured", fake_structured_call)

    with TestClient(app) as client:
        login(client)
        before = client.get("/api/board").json()

        response = client.post("/api/ai/chat", json={"message": "make bad update"})
        assert response.status_code == 200
        payload = response.json()
        assert payload["board_updated"] is False
        assert payload["update_rejected"] is True
        assert payload["updated_board"] is None

        after = client.get("/api/board").json()
        assert after == before
