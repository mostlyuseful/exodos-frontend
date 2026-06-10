"""
Streaming XML importer: reads LaunchBox MS-DOS.xml from XODOSMetadata.zip
and inserts game records into the SQLite database.

Uses xml.etree.ElementTree.iterparse to process one <Game> at a time,
keeping memory under ~50 MB for the full 37 MB / 7,634-game file.
"""

import io
import logging
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from . import config
from .database import init_db
from .resolver import resolve_game_zips

logger = logging.getLogger(__name__)

def _parse_date(value: str | None) -> Optional[str]:
    """Parse LaunchBox datetime to ISO date string (YYYY-MM-DD)."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        return dt.strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        logger.debug("Unparseable date: %r", value)
        return value[:10] if len(value) >= 10 else value


def _parse_bool(value: str | None) -> int:
    """Parse 'true'/'false' to 1/0."""
    return 1 if value and value.strip().lower() == "true" else 0


def _str_or_none(value: str | None) -> str | None:
    """Return str value or None — never 'None' string."""
    return value if value else None


# XML element tag → (db_column, converter_fn)
# converter_fn: str | None → typed value
FIELD_MAP: dict[str, tuple[str, callable]] = {
    "ID": ("id", _str_or_none),
    "DatabaseID": ("database_id", lambda v: int(v) if v else None),
    "Title": ("title", _str_or_none),
    "SortTitle": ("sort_title", _str_or_none),
    "Platform": ("platform", _str_or_none),
    "Developer": ("developer", _str_or_none),
    "Publisher": ("publisher", _str_or_none),
    "Genre": ("genre", _str_or_none),
    "Series": ("series", _str_or_none),
    "Source": ("source", _str_or_none),
    "ReleaseDate": ("release_date", _parse_date),
    "ReleaseType": ("release_type", _str_or_none),
    "Rating": ("rating", _str_or_none),
    "CommunityStarRating": ("community_rating", lambda v: float(v) if v else None),
    "CommunityStarRatingTotalVotes": ("community_votes", lambda v: int(v) if v else None),
    "PlayMode": ("play_mode", _str_or_none),
    "MaxPlayers": ("max_players", lambda v: int(v) if v else None),
    "Notes": ("description", _str_or_none),
    "VideoUrl": ("video_url", _str_or_none),
    "WikipediaURL": ("wikipedia_url", _str_or_none),
    "ManualPath": ("manual_path", _str_or_none),
    "ApplicationPath": ("application_path", _str_or_none),
    "RootFolder": ("root_folder", _str_or_none),
    "Status": ("status", _str_or_none),
    "CloneOf": ("clone_of", _str_or_none),
    "Region": ("region", _str_or_none),
    "Version": ("version", _str_or_none),
    "PlayCount": ("play_count", lambda v: int(v) if v else 0),
    "PlayTime": ("play_time", lambda v: int(v) if v else 0),
    "Broken": ("is_broken", _parse_bool),
    "Hide": ("is_hidden", _parse_bool),
    "Completed": ("is_completed", _parse_bool),
}

BATCH_SIZE = 500


def parse_game(element: ET.Element, data_dir: Path) -> dict:
    """Extract a game record dict from a <Game> Element."""
    row: dict[str, any] = {}
    text_by_tag: dict[str, str | None] = {}

    for child in element:
        text = child.text.strip() if child.text else None
        text = text if text else None
        text_by_tag[child.tag] = text

    for xml_tag, (db_col, converter) in FIELD_MAP.items():
        raw = text_by_tag.get(xml_tag)
        row[db_col] = converter(raw)

    # Compute game_zip_path — set to None initially, resolved after import
    title = row.get("title") or ""
    row["game_zip_path"] = None  # will be resolved later

    # Add fallback for missing fields
    row.setdefault("platform", "MS-DOS")
    row.setdefault("is_favorite", 0)
    row.setdefault("play_count", 0)
    row.setdefault("play_time", 0)
    row.setdefault("is_broken", 0)
    row.setdefault("is_hidden", 0)
    row.setdefault("is_completed", 0)

    return row


def import_xml(conn, data_dir: Path, metadata_zip: Path) -> int:
    """
    Stream-parse MS-DOS.xml from the metadata zip and insert games into the DB.

    Returns the number of games imported.
    """
    logger.info("Starting XML import from %s", metadata_zip)

    if not metadata_zip.exists():
        raise FileNotFoundError(f"Metadata zip not found: {metadata_zip}")

    init_db(conn)

    import_date = datetime.now(timezone.utc).isoformat()

    columns = [col for col, _ in FIELD_MAP.values()]
    columns += ["game_zip_path", "metadata_import_date"]

    placeholders = ", ".join("?" for _ in columns)
    insert_sql = (
        f"INSERT OR REPLACE INTO games ({', '.join(columns)}) "
        f"VALUES ({placeholders})"
    )

    with zipfile.ZipFile(metadata_zip, "r") as zf:
        xml_file = zf.open(config.XML_PATH_IN_ZIP)

        # Parse with iterparse — stream from zip without loading full 37MB into memory
        context = ET.iterparse(xml_file, events=("end",))

    batch: list[tuple] = []
    total = 0
    ns_prefix = "{LaunchBox}"  # unlikely but handle namespace if present

    for event, elem in context:
        if elem.tag == "Game":
            try:
                row = parse_game(elem, data_dir)
                row["metadata_import_date"] = import_date
                values = tuple(row.get(col) for col in columns)
                batch.append(values)
            except Exception:
                logger.exception("Failed to parse game element, skipping")
            finally:
                elem.clear()  # free memory

            if len(batch) >= BATCH_SIZE:
                conn.executemany(insert_sql, batch)
                conn.commit()
                total += len(batch)
                logger.info("Imported %d games...", total)
                batch = []

    # Flush remaining
    if batch:
        conn.executemany(insert_sql, batch)
        conn.commit()
        total += len(batch)

    logger.info("XML import complete: %d games imported", total)

    # Resolve game zip paths by scanning the actual directory
    all_titles = [r["title"] for r in conn.execute("SELECT title FROM games").fetchall()]
    title_map = resolve_game_zips(data_dir, all_titles)
    if title_map:
        for db_title, zip_path in title_map.items():
            conn.execute(
                "UPDATE games SET game_zip_path = ? WHERE title = ?",
                (str(zip_path), db_title),
            )
        conn.commit()
        logger.info("Resolved %d game zip paths", len(title_map))

    # Populate Editor's Picks playlist from LaunchBox favorites
    import_editors_picks(conn, metadata_zip)

    return total


def import_editors_picks(conn, metadata_zip: Path) -> None:
    """Create Editor's Picks playlist from LaunchBox <Favorite> tags."""
    import xml.etree.ElementTree as ET

    # Check if playlist already exists
    existing = conn.execute(
        "SELECT id FROM playlists WHERE name = 'Editor''s Picks'"
    ).fetchone()
    playlist_id = existing["id"] if existing else None

    if playlist_id is None:
        import uuid
        from datetime import datetime, timezone
        playlist_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            "INSERT INTO playlists (id, name, created_at) VALUES (?, 'Editor''s Picks', ?)",
            (playlist_id, now),
        )
        logger.info("Created Editor's Picks playlist")

    # Read favorites from XML
    lb_favs: set[str] = set()
    try:
        with zipfile.ZipFile(str(metadata_zip)) as zf:
            for candidate in ["xml/all/MS-DOS.xml", "MS-DOS.xml"]:
                try:
                    content = zf.read(candidate).decode("utf-8", errors="replace")
                    break
                except KeyError:
                    continue
            else:
                logger.warning("Could not find XML in metadata zip for Editor's Picks")
                return

        root = ET.fromstring(content)
        for game in root.findall("Game"):
            fav_el = game.find("Favorite")
            title_el = game.find("Title")
            if fav_el is not None and title_el is not None and title_el.text:
                if fav_el.text and fav_el.text.lower() == "true":
                    lb_favs.add(title_el.text)
    except Exception:
        logger.warning("Failed to read favorites from XML", exc_info=True)
        return

    # Map titles to game IDs and insert
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    added = 0
    for r in conn.execute("SELECT id, title FROM games").fetchall():
        if r["title"] in lb_favs:
            conn.execute(
                "INSERT OR IGNORE INTO playlist_games (playlist_id, game_id, added_at) VALUES (?, ?, ?)",
                (playlist_id, r["id"], now),
            )
            added += 1

    conn.commit()
    logger.info("Editor's Picks: %d/%d games added", added, len(lb_favs))


def needs_import(conn, metadata_zip: Path) -> bool:
    """Check if the DB needs (re-)importing from the XML."""
    row = conn.execute("SELECT COUNT(*) AS cnt FROM games").fetchone()
    if row["cnt"] == 0:
        return True

    if not metadata_zip.exists():
        return False

    # Compare XML modification time against last import
    last_import = conn.execute(
        "SELECT metadata_import_date FROM games ORDER BY metadata_import_date DESC LIMIT 1"
    ).fetchone()

    if last_import is None or not last_import["metadata_import_date"]:
        return True

    xml_mtime = metadata_zip.stat().st_mtime
    import_dt = datetime.fromisoformat(last_import["metadata_import_date"])
    import_ts = import_dt.timestamp()

    return xml_mtime > import_ts


def run_on_startup(conn, data_dir: Path = None, metadata_zip: Path = None) -> int:
    """Run import if needed. Called from main.py on startup."""
    if data_dir is None:
        data_dir = config.DATA_DIR
    if metadata_zip is None:
        metadata_zip = config.METADATA_ZIP

    init_db(conn)  # ensure schema exists before checking

    if needs_import(conn, metadata_zip):
        return import_xml(conn, data_dir, metadata_zip)
    else:
        cnt = conn.execute("SELECT COUNT(*) AS cnt FROM games").fetchone()
        logger.info("XML import not needed — %d games in database", cnt["cnt"])
        return 0
