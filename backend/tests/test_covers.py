"""Tests for cover extraction and placeholder generation."""

import sqlite3
import zipfile
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from ..main import app
from .. import database as db_module
from .. import covers as covers_module
from .. import config


def _setup_covers_db(conn: sqlite3.Connection):
    """Create test DB with games that have/not video extras."""
    db_module.init_db(conn)
    conn.executemany(
        """INSERT INTO games (id, title, release_date, play_count)
        VALUES (?, ?, ?, ?)""",
        [
            ("cov-001", "Game With Video", "1995-01-01", 0),
            ("cov-002", "Game Without Video", "1990-01-01", 0),
        ],
    )
    conn.commit()


def test_generate_placeholder(tmp_path):
    """Placeholder image is created."""
    path = covers_module._generate_placeholder(tmp_path)
    assert path.exists()
    assert path.suffix == ".jpg"
    # Verify it's a valid JPEG
    with open(path, "rb") as f:
        header = f.read(4)
    assert header[:2] == b"\xff\xd8"  # JPEG magic


def test_extract_frame_mocked(tmp_path):
    """ffmpeg is called with correct arguments."""
    output = tmp_path / "cov-001.jpg"

    # Create a tiny test zip with a "video"
    zip_path = tmp_path / "test.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/test.mp4", b"fake video data")

    with mock.patch("subprocess.run") as mock_run:
        mock_run.return_value = mock.MagicMock(returncode=0)

        result = covers_module.extract_frame(str(zip_path), "Videos/MS-DOS/test.mp4", output)
        assert result is True

        # Verify ffmpeg was called
        mock_run.assert_called_once()
        args = mock_run.call_args[0][0]
        assert args[0] == "ffmpeg"
        assert "-ss" in args
        assert "-vframes" in args
        assert "1" in args
        assert str(output) in args


def test_extract_frame_failure_fallback(tmp_path):
    """When ffmpeg fails, extract_frame returns False."""
    output = tmp_path / "cov-fail.jpg"
    zip_path = tmp_path / "test.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/test.mp4", b"bad data")

    with mock.patch("subprocess.run") as mock_run:
        mock_run.side_effect = Exception("ffmpeg crash")
        result = covers_module.extract_frame(str(zip_path), "Videos/MS-DOS/test.mp4", output)
        assert result is False


def test_check_ffmpeg_present():
    """_check_ffmpeg returns True when ffmpeg exists."""
    with mock.patch("subprocess.run") as mock_run:
        mock_run.return_value = mock.MagicMock(returncode=0)
        assert covers_module._check_ffmpeg() is True


def test_check_ffmpeg_missing():
    """_check_ffmpeg returns False when ffmpeg is not found."""
    with mock.patch("subprocess.run") as mock_run:
        mock_run.side_effect = FileNotFoundError()
        assert covers_module._check_ffmpeg() is False


def test_game_list_includes_cover_url():
    """Game list items include a cover_url field."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_covers_db(conn)
    db_module.set_connection(conn)
    client = TestClient(app)

    resp = client.get("/api/games?limit=1")
    data = resp.json()
    game = data["games"][0]
    assert "cover_url" in game
    assert game["cover_url"].startswith("/covers/")


def test_game_detail_includes_cover_url():
    """Game detail includes cover_url."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_covers_db(conn)
    db_module.set_connection(conn)
    client = TestClient(app)

    resp = client.get("/api/games/cov-001")
    data = resp.json()
    assert "cover_url" in data
    assert data["cover_url"] == "/covers/cov-001.jpg"
