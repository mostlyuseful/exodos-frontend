"""
Cover extraction: ffmpeg frame from game videos, placeholder for games without video.
Runs as a background task after import.
"""

import logging
import os
import sqlite3
import subprocess
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import config

logger = logging.getLogger(__name__)

PLACEHOLDER_FILENAME = "__placeholder.jpg"


def _check_ffmpeg() -> bool:
    """Check if ffmpeg is available."""
    try:
        subprocess.run(
            ["ffmpeg", "-version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def _generate_placeholder(covers_dir: Path) -> Path:
    """Generate a simple gray placeholder JPEG image."""
    placeholder_path = covers_dir / PLACEHOLDER_FILENAME
    if placeholder_path.exists():
        return placeholder_path

    from PIL import Image

    img = Image.new("RGB", (400, 300), color=(40, 40, 50))
    # Draw a subtle border
    for x in range(400):
        for y in range(3):
            img.putpixel((x, y), (60, 60, 70))
            img.putpixel((x, 297 + y), (60, 60, 70))
    for y in range(300):
        for x in range(3):
            img.putpixel((x, y), (60, 60, 70))
            img.putpixel((397 + x, y), (60, 60, 70))

    covers_dir.mkdir(parents=True, exist_ok=True)
    img.save(placeholder_path, "JPEG", quality=85)
    logger.info("Generated placeholder image: %s", placeholder_path)
    return placeholder_path


def extract_frame(video_zip_path: str, member_path: str, output_path: Path) -> bool:
    """
    Extract a frame from a video inside a GameData zip.

    Extracts the video to a temp file, runs ffmpeg to grab a frame at 5 seconds,
    and saves it to output_path. Returns True on success.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp_path = tmp.name
        try:
            with zipfile.ZipFile(video_zip_path, "r") as zf:
                with zf.open(member_path) as src:
                    while chunk := src.read(65536):
                        tmp.write(chunk)

            # Flush buffered writes so ffmpeg sees the complete file
            tmp.flush()
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    "5",  # 5 seconds in — avoids intros
                    "-i",
                    tmp_path,
                    "-vframes",
                    "1",
                    "-q:v",
                    "2",
                    str(output_path),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
                check=True,
            )
            return True
        except Exception:
            logger.warning(
                "Failed to extract frame for %s", Path(member_path).name, exc_info=True
            )
            return False
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def extract_all_covers(conn) -> int:
    """
    Extract covers for all games with video extras.
    Uses placeholder for games without video. Runs as a background task.

    Returns number of covers extracted.
    """
    conn.row_factory = sqlite3.Row
    ffmpeg_ok = _check_ffmpeg()
    if not ffmpeg_ok:
        logger.warning("ffmpeg not found — all covers will be placeholders")
        return 0

    covers_dir = config.COVERS_DIR
    placeholder_path = _generate_placeholder(covers_dir)
    now = datetime.now(timezone.utc).isoformat()

    # Get all games with their video extras
    video_rows = conn.execute(
        """SELECT e.game_id, e.zip_path, e.file_path, g.title
        FROM game_extras e JOIN games g ON g.id = e.game_id
        WHERE e.extra_type = 'video'"""
    ).fetchall()

    if not video_rows:
        logger.info("No video extras found — waiting for GameData scan to complete")
        return 0

    # Get all game IDs for placeholder assignment
    all_game_ids = {
        r["id"]
        for r in conn.execute("SELECT id FROM games").fetchall()
    }

    extracted = 0
    for idx, row in enumerate(video_rows):
        if idx > 0 and idx % 100 == 0:
            logger.info("Processed %d/%d covers...", idx, len(video_rows))

        game_id = row["game_id"]
        output_path = covers_dir / f"{game_id}.jpg"

        # Skip if already extracted
        if output_path.exists():
            # Ensure cover table has the record
            conn.execute(
                """INSERT OR IGNORE INTO covers (game_id, source, file_path, extracted_at)
                VALUES (?, 'video_frame', ?, ?)""",
                (game_id, str(output_path), now),
            )
            extracted += 1
            continue

        success = extract_frame(row["zip_path"], row["file_path"], output_path)
        if success:
            conn.execute(
                """INSERT OR REPLACE INTO covers (game_id, source, file_path, extracted_at)
                VALUES (?, 'video_frame', ?, ?)""",
                (game_id, str(output_path), now),
            )
            extracted += 1
            logger.info("Extracted cover for %s", row["title"])
        else:
            # Fall back to placeholder
            conn.execute(
                """INSERT OR IGNORE INTO covers (game_id, source, file_path, extracted_at)
                VALUES (?, 'placeholder', ?, ?)""",
                (game_id, str(placeholder_path), now),
            )

    # Assign placeholders to games without video extras
    with_video_ids = {r["game_id"] for r in video_rows}
    without_video_ids = all_game_ids - with_video_ids

    if without_video_ids:
        for game_id in without_video_ids:
            conn.execute(
                """INSERT OR IGNORE INTO covers (game_id, source, file_path, extracted_at)
                VALUES (?, 'placeholder', ?, ?)""",
                (game_id, str(placeholder_path), now),
            )

    conn.commit()
    logger.info(
        "Cover extraction complete: %d from video, %d placeholders",
        extracted,
        len(without_video_ids),
    )
    return extracted


def extract_boxart_covers(conn) -> int:
    """
    Extract box art covers from XODOSMetadata.zip's Box - Front images.
    Matches image filenames to DB titles using the normalizing resolver.
    Only replaces placeholder covers — doesn't touch video_frame or existing box_art.
    """
    conn.row_factory = sqlite3.Row
    import re
    from .resolver import _normalize

    meta_zip = config.DATA_DIR / "Content" / "XODOSMetadata.zip"
    if not meta_zip.is_file():
        logger.warning("Metadata zip not found for box art extraction")
        return 0

    covers_dir = config.COVERS_DIR
    now = datetime.now(timezone.utc).isoformat()

    # Parse Box - Front image entries from the zip (handles region subdirs)
    title_pattern = re.compile(
        r"^Images/MS-DOS/Box - Front/(?:[^/]+/)?(.+?)-\d+\.[a-z]+$", re.IGNORECASE
    )
    image_entries: dict[str, str] = {}  # image_title → zip member path
    try:
        with zipfile.ZipFile(str(meta_zip)) as zf:
            for name in zf.namelist():
                m = title_pattern.match(name)
                if m:
                    img_title = m.group(1)
                    if img_title not in image_entries:
                        image_entries[img_title] = name
    except Exception:
        logger.warning("Failed to read metadata zip for box art", exc_info=True)
        return 0

    if not image_entries:
        return 0

    logger.info("Found %d box art images in metadata zip", len(image_entries))

    # Build normalized image title → image title map
    norm_to_img: dict[str, str] = {}
    for img_title in image_entries:
        n = _normalize(img_title)
        if n not in norm_to_img:
            norm_to_img[n] = img_title

    # Match DB titles to box art — only for games with placeholder covers
    db_rows = conn.execute(
        """SELECT g.id, g.title FROM games g
           JOIN covers c ON c.game_id = g.id
           WHERE c.source = 'placeholder'"""
    ).fetchall()

    extracted = 0
    last_report = time.time()

    # Open metadata zip once — 5GB file on network mount, opening is expensive
    try:
        meta_zf = zipfile.ZipFile(str(meta_zip))
    except Exception:
        logger.warning("Failed to open metadata zip for box art", exc_info=True)
        return 0

    try:
        for idx, row in enumerate(db_rows, 1):
            now_ts = time.time()
            if now_ts - last_report >= 30:
                logger.info(
                    "Box art: processed %d/%d placeholder games, %d extracted so far...",
                    idx,
                    len(db_rows),
                    extracted,
                )
                last_report = now_ts

            n = _normalize(row["title"])
            img_title = norm_to_img.get(n)
            if img_title is None:
                continue

            game_id = row["id"]
            output_path = covers_dir / f"{game_id}.jpg"
            zip_member = image_entries[img_title]

            try:
                with meta_zf.open(zip_member) as src:
                    output_path.write_bytes(src.read())
                conn.execute(
                    """INSERT OR REPLACE INTO covers (game_id, source, file_path, extracted_at)
                    VALUES (?, 'box_art', ?, ?)""",
                    (game_id, str(output_path), now),
                )
                extracted += 1
            except Exception:
                logger.warning(
                    "Failed to extract box art for %s", row["title"], exc_info=True
                )

    finally:
        meta_zf.close()

    if extracted:
        conn.commit()

    logger.info("Box art extraction: %d covers from metadata zip", extracted)
    return extracted


def run_on_startup(conn) -> int:
    """Run cover extraction if covers are missing or have placeholders."""
    total = conn.execute("SELECT COUNT(*) AS cnt FROM covers").fetchone()["cnt"]
    placeholders = conn.execute(
        "SELECT COUNT(*) AS cnt FROM covers WHERE source = 'placeholder'"
    ).fetchone()["cnt"]
    if total > 0 and placeholders == 0:
        logger.info("Cover extraction not needed — %d real covers in DB", total)
        return 0
    if placeholders > 0:
        logger.info(
            "Cover extraction: %d placeholders remaining out of %d total, resuming...",
            placeholders,
            total,
        )
    result = extract_all_covers(conn)
    # After video extraction, fill remaining placeholders with box art
    remaining = conn.execute(
        "SELECT COUNT(*) AS cnt FROM covers WHERE source = 'placeholder'"
    ).fetchone()["cnt"]
    if remaining > 0:
        extract_boxart_covers(conn)
    return result
