"""
Launch DOS games via dosbox-pure-unleashed subprocess.
"""

import logging
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

DOSBOX_BIN = "/usr/bin/dosbox-pure-unleashed"


def launch_game(zip_path: str) -> subprocess.Popen | None:
    """
    Launch dosbox-pure-unleashed with the given game zip.

    Returns the Popen object on success, None if the binary is missing.
    Raises FileNotFoundError if the game zip doesn't exist.
    """
    if not os.path.isfile(zip_path):
        raise FileNotFoundError(f"Game zip not found: {zip_path}")

    if not os.path.isfile(DOSBOX_BIN):
        logger.error("dosbox-pure-unleashed not found at %s", DOSBOX_BIN)
        return None

    logger.info("Launching: %s %s", DOSBOX_BIN, zip_path)
    proc = subprocess.Popen(
        [DOSBOX_BIN, zip_path],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        start_new_session=True,  # detach from parent process
    )
    return proc


def record_play(conn, game_id: str) -> None:
    """
    Increment play_count and update last_played timestamp.
    """
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "UPDATE games SET play_count = play_count + 1, last_played = ? WHERE id = ?",
        (now, game_id),
    )
    conn.commit()
    logger.info("Recorded play for game %s at %s", game_id, now)
