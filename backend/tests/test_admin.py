"""Tests for admin endpoints: reimport trigger + status."""

import sqlite3
from unittest import mock

from fastapi.testclient import TestClient

from ..main import app
from .. import database as db_module
from ..routes import admin as admin_routes


def _setup_admin_db(conn: sqlite3.Connection):
    db_module.init_db(conn)
    conn.execute(
        """INSERT INTO games (id, title, play_count, metadata_import_date)
        VALUES (?, ?, ?, ?)""",
        ("adm-001", "Admin Test", 0, "2026-01-01T00:00:00+00:00"),
    )
    conn.commit()


def _make_client():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_admin_db(conn)
    db_module.set_connection(conn)
    return TestClient(app), conn


def test_get_status():
    """GET /api/admin/status returns DB stats."""
    client, _ = _make_client()
    resp = client.get("/api/admin/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["games"] == 1
    assert data["extras"] == 0
    assert data["covers"] == 0
    assert data["last_import"] == "2026-01-01T00:00:00+00:00"
    assert data["import_running"] is False


def test_post_reimport_while_running():
    """POST /api/admin/reimport returns 409 if already running."""
    client, _ = _make_client()
    # Fake that import is running
    admin_routes._import_state["running"] = True
    resp = client.post("/api/admin/reimport")
    assert resp.status_code == 409
    admin_routes._import_state["running"] = False  # cleanup


def test_post_reimport_starts_background_task():
    """POST /api/admin/reimport starts background thread."""
    client, _ = _make_client()
    with mock.patch("backend.routes.admin.threading.Thread") as MockThread:
        resp = client.post("/api/admin/reimport")
        assert resp.status_code == 200
        assert resp.json()["status"] == "importing"
        MockThread.assert_called_once()
