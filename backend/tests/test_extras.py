"""Tests for extras listing in game detail and extras streaming."""

import sqlite3
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from ..main import app
from .. import database as db_module


def _setup_extras_db(conn: sqlite3.Connection, tmp_path: Path):
    """Create test DB with a game that has extras."""
    db_module.init_db(conn)
    conn.execute(
        """INSERT INTO games (id, title, release_date, play_count)
        VALUES (?, ?, ?, ?)""",
        ("ext-001", "Test Game", "1995-01-01", 0),
    )

    # Create a test GameData zip
    zip_path = tmp_path / "Test Game (1995).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/Test Game (1995).mp4", b"fake video content here")
        zf.writestr("Manuals/MS-DOS/Test Game (1995).pdf", b"fake pdf content")

    conn.executemany(
        """INSERT INTO game_extras (game_id, extra_type, file_path, zip_path, file_size)
        VALUES (?, ?, ?, ?, ?)""",
        [
            ("ext-001", "video", "Videos/MS-DOS/Test Game (1995).mp4", str(zip_path), 24),
            ("ext-001", "manual", "Manuals/MS-DOS/Test Game (1995).pdf", str(zip_path), 16),
        ],
    )
    conn.commit()


def _make_client(tmp_path):
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_extras_db(conn, tmp_path)
    db_module.set_connection(conn)
    return TestClient(app), conn


def test_detail_includes_extras(tmp_path):
    """GET /api/games/:id includes extras array."""
    client, _ = _make_client(tmp_path)
    resp = client.get("/api/games/ext-001")
    assert resp.status_code == 200
    data = resp.json()
    assert "extras" in data
    extras = {e["type"]: e["path"] for e in data["extras"]}
    assert len(extras) == 2
    assert extras["video"] == "Videos/MS-DOS/Test Game (1995).mp4"
    assert extras["manual"] == "Manuals/MS-DOS/Test Game (1995).pdf"


def test_detail_no_extras(tmp_path):
    """Game with no extras returns empty array."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    db_module.init_db(conn)
    conn.execute(
        "INSERT INTO games (id, title, play_count) VALUES (?, ?, ?)",
        ("ext-002", "No Extras", 0),
    )
    conn.commit()
    db_module.set_connection(conn)
    client = TestClient(app)

    resp = client.get("/api/games/ext-002")
    assert resp.status_code == 200
    assert resp.json()["extras"] == []


def test_stream_video(tmp_path):
    """GET /api/extras/:id/video streams the video file."""
    client, _ = _make_client(tmp_path)
    resp = client.get("/api/extras/ext-001/video")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "video/mp4"
    assert "inline" in resp.headers["content-disposition"]
    assert resp.content == b"fake video content here"


def test_stream_manual(tmp_path):
    """GET /api/extras/:id/manual streams the PDF."""
    client, _ = _make_client(tmp_path)
    resp = client.get("/api/extras/ext-001/manual")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content == b"fake pdf content"


def test_stream_extra_not_found(tmp_path):
    """Requesting an extra type that doesn't exist returns 404."""
    client, _ = _make_client(tmp_path)
    resp = client.get("/api/extras/ext-001/music")
    assert resp.status_code == 404


def test_stream_invalid_type():
    """Invalid extra types return 400."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    db_module.init_db(conn)
    db_module.set_connection(conn)
    client = TestClient(app)
    resp = client.get("/api/extras/ext-001/invalid")
    assert resp.status_code == 400


def test_stream_range_request(tmp_path):
    """Range header returns 206 partial content."""
    client, _ = _make_client(tmp_path)
    resp = client.get(
        "/api/extras/ext-001/video",
        headers={"Range": "bytes=0-4"},
    )
    assert resp.status_code == 206
    assert resp.content == b"fake "
    assert "bytes 0-4/" in resp.headers.get("content-range", "")


def test_stream_zip_missing():
    """When the GameData zip is gone, return 404."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    db_module.init_db(conn)
    conn.execute("INSERT INTO games (id, title, play_count) VALUES (?, ?, ?)", ("ext-003", "Z", 0))
    conn.execute(
        "INSERT INTO game_extras (game_id, extra_type, file_path, zip_path, file_size) VALUES (?, ?, ?, ?, ?)",
        ("ext-003", "video", "v.mp4", "/nonexistent/path.zip", 0),
    )
    conn.commit()
    db_module.set_connection(conn)
    client = TestClient(app)
    resp = client.get("/api/extras/ext-003/video")
    assert resp.status_code == 404
