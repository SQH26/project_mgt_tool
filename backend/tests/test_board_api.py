import copy
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import DEFAULT_BOARD_STATE, app


def login(client: TestClient) -> None:
    response = client.post(
        "/api/login",
        json={"username": "user", "password": "password"},
    )
    assert response.status_code == 200


def test_db_auto_creates_and_seeds(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))

    with TestClient(app) as client:
        assert db_file.exists()
        unauthorized = client.get("/api/board")
        assert unauthorized.status_code == 401

        login(client)
        board_response = client.get("/api/board")
        assert board_response.status_code == 200
        payload = board_response.json()
        assert payload["schema_version"] == 1
        assert len(payload["columns"]) == 5


def test_put_board_persists_updates(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))

    with TestClient(app) as client:
        login(client)
        current = client.get("/api/board").json()
        updated = copy.deepcopy(current)
        updated["columns"][0]["title"] = "Renamed Backlog"

        put_response = client.put("/api/board", json=updated)
        assert put_response.status_code == 200

        fetched_again = client.get("/api/board")
        assert fetched_again.status_code == 200
        assert fetched_again.json()["columns"][0]["title"] == "Renamed Backlog"


def test_invalid_board_payload_rejected(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))

    with TestClient(app) as client:
        login(client)
        board = client.get("/api/board").json()

        # Remove one card from the map while still referenced by a column.
        board["cards"].pop("card-1")

        response = client.put("/api/board", json=board)
        assert response.status_code == 422
        assert "missing card IDs" in response.json()["detail"]


def test_invalid_credentials_rejected(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "pm-test.db"
    monkeypatch.setenv("PM_DB_PATH", str(db_file))

    with TestClient(app) as client:
        response = client.post(
            "/api/login",
            json={"username": "user", "password": "wrong"},
        )
        assert response.status_code == 401
