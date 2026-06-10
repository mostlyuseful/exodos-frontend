"""Tests for the game launch endpoint and subprocess spawning."""

import os
import sqlite3
from unittest import mock

from fastapi.testclient import TestClient

from ..main import app
from .. import database as db_module, launcher


def _setup_launch_db(conn: sqlite3.Connection):
    db_module.init_db(conn)
    conn.execute(
        """INSERT INTO games (id, title, game_zip_path, play_count)
        VALUES (?, ?, ?, ?)""",
        ("launch-001", "Test Game", "/tmp/fake/games/Test Game.zip", 5),
    )
    conn.execute(
        """INSERT INTO games (id, title, game_zip_path, play_count)
        VALUES (?, ?, ?, ?)""",
        ("launch-002", "Missing Game", "/tmp/nonexistent/zipfile.zip", 0),
    )
    conn.commit()


def _make_client():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_launch_db(conn)
    db_module.set_connection(conn)
    return TestClient(app), conn


def test_launch_game_not_found():
    """Launching a non-existent game ID returns 404."""
    client, _ = _make_client()
    resp = client.post("/api/games/fake-id/launch")
    assert resp.status_code == 404


def test_launch_zip_missing():
    """Launching a game whose zip doesn't exist returns 404."""
    client, _ = _make_client()
    resp = client.post("/api/games/launch-002/launch")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_launch_successful():
    """Successful launch spawns subprocess and increments play count."""
    client, conn = _make_client()
    with mock.patch.object(launcher, "launch_game") as mock_launch:
        mock_proc = mock.MagicMock()
        mock_launch.return_value = mock_proc

        resp = client.post("/api/games/launch-001/launch")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "launched"
        assert data["game_id"] == "launch-001"

        # Verify play count incremented
        row = conn.execute(
            "SELECT play_count, last_played FROM games WHERE id = ?",
            ("launch-001",),
        ).fetchone()
        assert row["play_count"] == 6
        assert row["last_played"] is not None

        # Verify correct args passed to launcher
        mock_launch.assert_called_once_with("/tmp/fake/games/Test Game.zip")


def test_launch_binary_missing():
    """When dosbox-pure-unleashed is not installed, returns 500."""
    client, _ = _make_client()
    with mock.patch.object(launcher, "launch_game") as mock_launch:
        mock_launch.return_value = None  # binary missing

        resp = client.post("/api/games/launch-001/launch")
        assert resp.status_code == 500
        assert "not found" in resp.json()["detail"].lower()


def test_launch_game_raises_file_not_found():
    """When launcher raises FileNotFoundError, endpoint returns 404."""
    client, _ = _make_client()
    with mock.patch.object(launcher, "launch_game") as mock_launch:
        mock_launch.side_effect = FileNotFoundError("No such file")

        resp = client.post("/api/games/launch-001/launch")
        assert resp.status_code == 404


def test_patch_favorite_toggle():
    """PATCH /api/games/:id with favorite=true updates the column."""
    client, conn = _make_client()
    resp = client.patch("/api/games/launch-001", json={"favorite": True})
    assert resp.status_code == 200

    row = conn.execute(
        "SELECT is_favorite FROM games WHERE id = ?", ("launch-001",)
    ).fetchone()
    assert row["is_favorite"] == 1

    # Toggle off
    resp = client.patch("/api/games/launch-001", json={"favorite": False})
    assert resp.status_code == 200
    row = conn.execute(
        "SELECT is_favorite FROM games WHERE id = ?", ("launch-001",)
    ).fetchone()
    assert row["is_favorite"] == 0
