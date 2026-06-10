"""
Scanner: discovers videos, manuals, and music in GameData zip files
and populates the game_extras table.
"""

import logging
import time
import re
import sqlite3
import zipfile
from pathlib import Path

from . import config
from .resolver import resolve_gamedata_zips

logger = logging.getLogger(__name__)

# Regex to strip " (YYYY).zip" suffix from GameData zip filenames
_TITLE_FROM_ZIP = re.compile(r"^(.+?)\s*\(\d{4}\)\.zip$", re.IGNORECASE)

# Detection patterns per extra type
EXTRAS_PATTERNS = {
    "video": re.compile(r"^Videos/MS-DOS/.+\.mp4$", re.IGNORECASE),
    "manual": re.compile(r"^Manuals/MS-DOS/.+\.pdf$", re.IGNORECASE),
    "music": re.compile(r"^Music/MS-DOS/", re.IGNORECASE),
}


def _zipname_to_title(zip_name: str) -> str | None:
    """Extract the game title from a GameData zip filename."""
    m = _TITLE_FROM_ZIP.match(zip_name)
    if m:
        return m.group(1)
    # Fallback: if no year pattern, try stripping .zip only
    if zip_name.lower().endswith(".zip"):
        return zip_name[:-4]
    return None


def scan_gamedata(conn, gamedata_dir: Path = None) -> int:
    """
    Scan all GameData zips and populate game_extras.

    Returns the number of extras found.
    """
    conn.row_factory = sqlite3.Row
    if gamedata_dir is None:
        gamedata_dir = config.GAMEDATA_DIR

    if not gamedata_dir.is_dir():
        logger.warning("GameData directory not found: %s", gamedata_dir)
        return 0

    # Build title → game_id + title lookup from DB
    db_rows = conn.execute("SELECT id, title FROM games").fetchall()
    db_titles = [r["title"] for r in db_rows]
    title_to_id = {r["title"]: r["id"] for r in db_rows}

    # Resolve GameData zips to DB titles using normalized matching
    title_map = resolve_gamedata_zips(gamedata_dir, db_titles)
    matched = len(title_map)
    logger.info("GameData scan: starting — %d zips matched, scanning for extras...", matched)

    total_extras = 0
    matched = len(title_map)
    last_report = time.time()
    for idx, (db_title, zip_path) in enumerate(title_map.items(), 1):
        now = time.time()
        if now - last_report >= 30:
            logger.info(
                "GameData scan: processed %d/%d zips, %d extras so far...",
                idx,
                matched,
                total_extras,
            )
            last_report = now
        game_id = title_to_id[db_title]
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                for member_name in zf.namelist():
                    for extra_type, pattern in EXTRAS_PATTERNS.items():
                        if pattern.match(member_name):
                            conn.execute(
                                """INSERT OR IGNORE INTO game_extras
                                (game_id, extra_type, file_path, zip_path, file_size)
                                VALUES (?, ?, ?, ?, ?)""",
                                (
                                    game_id,
                                    extra_type,
                                    member_name,
                                    str(zip_path),
                                    zf.getinfo(member_name).file_size,
                                ),
                            )
                            total_extras += 1
        except Exception:
            logger.warning("Failed to read GameData zip: %s", zip_path.name, exc_info=True)

    conn.commit()
    logger.info(
        "GameData scan complete: %d/%d zips matched, %d extras found",
        len(title_map), len(db_titles), total_extras,
    )
    return total_extras


def run_on_startup(conn, gamedata_dir: Path = None) -> int:
    """Run GameData scan if extras are incomplete."""
    extras_count = conn.execute("SELECT COUNT(*) AS cnt FROM game_extras").fetchone()["cnt"]

    # Check how many GameData zips exist vs how many have been scanned
    # Each matched zip typically has at least 1 video entry
    if gamedata_dir is None:
        gamedata_dir = config.GAMEDATA_DIR
    zip_count = len(list(gamedata_dir.glob("*.zip"))) if gamedata_dir.is_dir() else 0

    # Heuristic: if we have far fewer extras than zips, the scan was incomplete
    if extras_count > 0 and extras_count >= zip_count * 0.5:
        logger.info("GameData scan not needed — %d extras in DB", extras_count)
        return 0

    if extras_count > 0:
        logger.info(
            "GameData scan incomplete: %d extras for %d zips — re-scanning...",
            extras_count,
            zip_count,
        )
    return scan_gamedata(conn, gamedata_dir)
