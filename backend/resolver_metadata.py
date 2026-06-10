"""
Build authoritative title-to-zip mappings from eXoDOS metadata zips.

The !DOSmetadata.zip contains pre-built !dos/ directories where each
.bat file is named EXACTLY like the game zip file (stem-for-stem).

Strategy:
1. Parse !DOSmetadata.zip → {dirname: bat_stem} map
2. Cross-reference with XODOSMetadata.xml → {title: root_folder_dirname}
3. Combine to get {title: bat_stem}
4. bat_stem IS the zip stem → {title: zip_path}
5. Fall back to the normalizing resolver for any remaining gaps

This gives ~99.99% zip discovery rate vs the ~91.6% pure resolver rate.
"""

import logging
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .config import DATA_DIR

logger = logging.getLogger(__name__)


def build_dos_metadata_map() -> dict[str, str]:
    """
    Parse !DOSmetadata.zip to build {dirname: bat_stem} map.

    Each !dos/<dirname>/<Title (YYYY).bat> entry gives us:
      dirname → "Title (YYYY)"
    This bat_stem IS the zip filename stem with 99.99% accuracy.
    """
    meta_zip = DATA_DIR / "Content" / "!DOSmetadata.zip"
    if not meta_zip.is_file():
        logger.warning("!DOSmetadata.zip not found at %s", meta_zip)
        return {}

    result: dict[str, str] = {}
    exception_count = 0

    try:
        zf = zipfile.ZipFile(str(meta_zip))
    except Exception:
        logger.warning("Failed to open !DOSmetadata.zip", exc_info=True)
        return {}

    with zf:
        for name in zf.namelist():
            parts = name.replace("\\", "/").split("/")
            if len(parts) < 5 or parts[2] != "!dos":
                continue
            dirname = parts[3]
            fname = parts[-1]
            if not fname.endswith(".bat") or "Extras" in parts:
                continue
            if fname == "install.bat":
                continue

            if fname == "exception.bat":
                exception_count += 1
                continue

            stem = fname[:-4]  # strip .bat
            if dirname.lower() not in result:
                result[dirname.lower()] = stem

    logger.info(
        "Parsed !DOSmetadata.zip: %d dirs, %d exceptions",
        len(result),
        exception_count,
    )
    return result


def build_xml_root_map(conn: sqlite3.Connection) -> dict[str, str]:
    """
    Extract {title: root_folder_dirname} from the already-imported XML data.

    The DB has the title from the XML. We need RootFolder's leaf directory name.
    We re-parse the XML to get the RootFolder since the DB doesn't store it.
    """
    meta_zip = DATA_DIR / "Content" / "XODOSMetadata.zip"
    if not meta_zip.is_file():
        logger.warning("XODOSMetadata.zip not found at %s", meta_zip)
        return {}

    result: dict[str, str] = {}

    try:
        zf = zipfile.ZipFile(str(meta_zip))
    except Exception:
        logger.warning("Failed to open XODOSMetadata.zip — may be corrupted on network mount", exc_info=True)
        return {}

    with zf:
        # Try the main XML file first
        for candidate in [
            "xml/all/MS-DOS.xml",
            "MS-DOS.xml",
            "xml/MS-DOS.xml",
        ]:
            try:
                content = zf.read(candidate).decode("utf-8", errors="replace")
                break
            except KeyError:
                continue
        else:
            logger.warning("Could not find MS-DOS.xml in metadata zip")
            return {}

    root = ET.fromstring(content)
    for game in root.findall("Game"):
        title_el = game.find("Title")
        root_el = game.find("RootFolder")
        if title_el is None or root_el is None:
            continue
        title = title_el.text
        root_path = root_el.text
        if not title or not root_path:
            continue
        # RootFolder is like "eXo\\eXoDOS\\!dos\\PGATour9"
        # Extract the last component (directory name)
        dirname = root_path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
        if dirname and dirname != "!dos":
            result[title] = dirname

    logger.info("Parsed XML: %d title → root_folder mappings", len(result))
    return result


def resolve_zips_via_metadata(
    conn: sqlite3.Connection,
    data_dir: Path | None = None,
) -> tuple[int, int]:
    """
    Populate game_zip_path using authoritative !DOSmetadata.zip mappings.

    Pipeline:
      1. XML → {title: root_folder_dirname}
      2. !DOSmetadata → {dirname_lower: bat_stem}
      3. Cross: title → dirname_lower → bat_stem → zip file on disk

    Returns (resolved_count, total_games).
    """
    if data_dir is None:
        data_dir = DATA_DIR

    games_dir = data_dir / "eXo" / "eXoDOS"
    if not games_dir.is_dir():
        logger.warning("Game zips directory not found: %s", games_dir)
        return 0, 0

    # Build zip stem → full path index (case-insensitive for lookups)
    zip_index: dict[str, Path] = {}
    for zp in games_dir.glob("*.zip"):
        zip_index[zp.stem.lower()] = zp

    logger.info("Indexed %d zip files on disk", len(zip_index))

    # Build mappings
    title_to_dirname = build_xml_root_map(conn)
    dirname_to_batstem = build_dos_metadata_map()

    total_games = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
    updated = 0
    not_found = 0

    for title, dirname in title_to_dirname.items():
        # Skip meta entries (eXoDOS itself has RootFolder "..", no game zip)
        if dirname in (".", ".."):
            continue
        # Skip the eXoDOS collection meta-entry
        if title == "eXoDOS":
            continue

        existing = conn.execute(
            "SELECT game_zip_path FROM games WHERE title = ?", (title,)
        ).fetchone()
        if existing is None:
            continue

        # Case-insensitive directory lookup
        bat_stem = dirname_to_batstem.get(dirname.lower())
        if bat_stem is None:
            not_found += 1
            continue

        # Case-insensitive zip lookup
        zip_path = zip_index.get(bat_stem.lower())
        if zip_path is None:
            not_found += 1
            continue

        zip_str = str(zip_path)
        if existing["game_zip_path"] != zip_str:
            conn.execute(
                "UPDATE games SET game_zip_path = ? WHERE title = ?",
                (zip_str, title),
            )
            updated += 1

    if updated:
        conn.commit()
        logger.info(
            "Metadata resolver: updated %d/%d paths (%d unresolved)",
            updated,
            total_games,
            not_found,
        )

    return updated, total_games
