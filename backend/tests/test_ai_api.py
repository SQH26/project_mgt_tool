from pathlib import Path

from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app


def login(client: TestClient) -> None:
    response = client.post(
        "/api/login",
        json={"username": "user", "password": "password"},
    )
    assert response.status_code == 200


def test_ai_connectivity_requires_auth(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test-ai.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))

    with TestClient(app) as client:
        response = client.get("/api/ai/test")
        assert response.status_code == 401


def test_ai_connectivity_returns_model_response(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test-ai.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(main_module, "call_openrouter_chat", lambda prompt: "4")

    with TestClient(app) as client:
        login(client)
        response = client.get("/api/ai/test")
        assert response.status_code == 200
        payload = response.json()
        assert payload["model"] == "openai/gpt-oss-120b"
        assert payload["response"] == "4"


def test_ai_connectivity_returns_clear_error_when_key_missing(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test-ai.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    with TestClient(app) as client:
        login(client)
        response = client.get("/api/ai/test")
        assert response.status_code == 500
        assert response.json()["detail"] == "OPENROUTER_API_KEY is not configured"
