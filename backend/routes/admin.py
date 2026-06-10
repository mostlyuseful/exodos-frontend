"""Admin API routes: reimport, status."""

import logging
import sqlite3
import threading

from fastapi import APIRouter, Depends, HTTPException

from .. import database, importer, config

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/admin")

# In-memory state for background tasks
_import_state: dict = {"running": False, "last_error": None, "last_count": 0}


def get_db() -> sqlite3.Connection:
    conn = database.get_connection()
    if conn is None:
        raise HTTPException(status_code=503, detail="Database not initialized")
    conn.row_factory = sqlite3.Row
    return conn


def _run_reimport(conn: sqlite3.Connection):
    """Background task: re-import XML from disk."""
    global _import_state
    _import_state["running"] = True
    _import_state["last_error"] = None
    try:
        count = importer.import_xml(conn, config.DATA_DIR, config.METADATA_ZIP)
        _import_state["last_count"] = count
        logger.info("Reimport complete: %d games", count)
    except Exception as e:
        _import_state["last_error"] = str(e)
        logger.exception("Reimport failed")
    finally:
        _import_state["running"] = False


@router.post("/reimport")
def reimport(db: sqlite3.Connection = Depends(get_db)):
    """Force re-import of XML from disk. Runs in background."""
    if _import_state["running"]:
        raise HTTPException(status_code=409, detail="Import already in progress")

    threading.Thread(target=_run_reimport, args=(db,), daemon=True).start()
    return {"status": "importing"}


@router.get("/status")
def status(db: sqlite3.Connection = Depends(get_db)):
    """Return import status, DB stats, and cover extraction progress."""
    game_count = db.execute("SELECT COUNT(*) AS cnt FROM games").fetchone()["cnt"]
    extra_count = db.execute("SELECT COUNT(*) AS cnt FROM game_extras").fetchone()["cnt"]
    cover_count = db.execute("SELECT COUNT(*) AS cnt FROM covers").fetchone()["cnt"]
    cover_sources = {}
    for r in db.execute(
        "SELECT source, COUNT(*) AS cnt FROM covers GROUP BY source"
    ).fetchall():
        cover_sources[r["source"]] = r["cnt"]

    last_import = db.execute(
        "SELECT metadata_import_date FROM games ORDER BY metadata_import_date DESC LIMIT 1"
    ).fetchone()

    return {
        "games": game_count,
        "extras": extra_count,
        "covers": cover_count,
        "cover_sources": cover_sources,
        "last_import": last_import["metadata_import_date"] if last_import else None,
        "import_running": _import_state["running"],
        "last_import_error": _import_state["last_error"],
    }
