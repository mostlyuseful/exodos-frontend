"""Tests for the GameData zip scanner."""

import tempfile
import zipfile
from pathlib import Path

import pytest

from ..scanner import scan_gamedata, run_on_startup, _zipname_to_title
from .. import database as db_module


@pytest.fixture
def tmp_gamedata_dir(tmp_path):
    """Create a temporary GameData directory with test zips."""
    gamedata = tmp_path / "eXoDOS"
    gamedata.mkdir(parents=True)
    return gamedata


@pytest.fixture
def db_with_games():
    """Create an in-memory DB with test games."""
    import sqlite3
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    db_module.init_db(conn)
    conn.executemany(
        """INSERT INTO games (id, title, release_date)
        VALUES (?, ?, ?)""",
        [
            ("g-001", "Death Rally", "1996-09-06"),
            ("g-002", "Doom", "1993-12-10"),
            ("g-003", "11th Hour, The", "1995-01-01"),
        ],
    )
    conn.commit()
    return conn


def test_zipname_to_title():
    assert _zipname_to_title("Death Rally (1996).zip") == "Death Rally"
    assert _zipname_to_title("11th Hour, The (1995).zip") == "11th Hour, The"
    assert _zipname_to_title("10Rogue (1984).zip") == "10Rogue"
    assert _zipname_to_title("1993 (1992).zip") == "1993"
    assert _zipname_to_title("NoYear.zip") == "NoYear"
    assert _zipname_to_title("15 Puzzle, The (1982).zip") == "15 Puzzle, The"


def test_scan_detects_extras(db_with_games, tmp_gamedata_dir):
    """Scanner finds videos, manuals, and music inside GameData zips."""
    conn = db_with_games
    gamedata = tmp_gamedata_dir

    # Create a test zip with video + manual + music
    zip_path = gamedata / "Death Rally (1996).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/Death Rally (1996).mp4", b"fake video")
        zf.writestr("Manuals/MS-DOS/Death Rally (1996).pdf", b"fake pdf")
        zf.writestr("Music/MS-DOS/Death Rally (1996).S3M", b"fake music")

    count = scan_gamedata(conn, gamedata_dir=gamedata)
    assert count == 3

    rows = conn.execute(
        "SELECT extra_type, file_path FROM game_extras WHERE game_id = ? ORDER BY extra_type",
        ("g-001",),
    ).fetchall()

    types = [r["extra_type"] for r in rows]
    assert types == ["manual", "music", "video"]


def test_scan_skips_unmatched_zips(db_with_games, tmp_gamedata_dir):
    """Zips that don't match any game title are skipped."""
    conn = db_with_games
    gamedata = tmp_gamedata_dir

    zip_path = gamedata / "Unknown Game (2000).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/test.mp4", b"fake")

    count = scan_gamedata(conn, gamedata_dir=gamedata)
    assert count == 0


def test_scan_only_video_zip(db_with_games, tmp_gamedata_dir):
    """Zip with only a video gets detected."""
    conn = db_with_games
    gamedata = tmp_gamedata_dir

    zip_path = gamedata / "Doom (1993).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/Doom (1993).mp4", b"fake")

    count = scan_gamedata(conn, gamedata_dir=gamedata)
    assert count == 1

    row = conn.execute(
        "SELECT extra_type FROM game_extras WHERE game_id = ?", ("g-002",)
    ).fetchone()
    assert row["extra_type"] == "video"


def test_run_on_startup_first_run(db_with_games, tmp_gamedata_dir):
    """First run: extras table is empty, scan runs."""
    conn = db_with_games
    gamedata = tmp_gamedata_dir

    zip_path = gamedata / "Doom (1993).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/Doom (1993).mp4", b"fake")

    count = run_on_startup(conn, gamedata_dir=gamedata)
    assert count == 1


def test_run_on_startup_second_run(db_with_games, tmp_gamedata_dir):
    """Second run: extras already exist, scan skipped."""
    conn = db_with_games
    gamedata = tmp_gamedata_dir

    zip_path = gamedata / "Doom (1993).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/Doom (1993).mp4", b"fake")

    # First run
    count = run_on_startup(conn, gamedata_dir=gamedata)
    assert count == 1

    # Second run — should skip
    count = run_on_startup(conn, gamedata_dir=gamedata)
    assert count == 0


def test_scan_ignores_non_extra_files(db_with_games, tmp_gamedata_dir):
    """Files outside Videos/Manuals/Music dirs are not added as extras."""
    conn = db_with_games
    gamedata = tmp_gamedata_dir

    zip_path = gamedata / "Doom (1993).zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Videos/MS-DOS/Doom (1993).mp4", b"fake")
        zf.writestr("eXo/eXoDOS/!dos/Doom/Extras/stuff.txt", b"ignored")
        zf.writestr("random.txt", b"also ignored")

    count = scan_gamedata(conn, gamedata_dir=gamedata)
    assert count == 1  # only the video
