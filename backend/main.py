import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from . import database, importer, config, scanner, covers, resolver, resolver_metadata
from .routes.games import router as games_router
from .routes.extras import router as extras_router
from .routes.admin import router as admin_router
from .routes.playlists import router as playlists_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


def _resync_zip_paths(conn):
    """Re-resolve game_zip_path against current directory contents.

    Handles the case where the DB was imported before the resolver existed
    and had hardcoded `{title}.zip` paths, or where zip names changed on disk.
    """
    all_titles = [r["title"] for r in conn.execute("SELECT title FROM games").fetchall()]
    title_map = resolver.resolve_game_zips(config.DATA_DIR, all_titles)
    updated = 0
    for db_title, zip_path in title_map.items():
        existing = conn.execute(
            "SELECT game_zip_path FROM games WHERE title = ?", (db_title,)
        ).fetchone()
        if existing and existing["game_zip_path"] != str(zip_path):
            conn.execute(
                "UPDATE games SET game_zip_path = ? WHERE title = ?",
                (str(zip_path), db_title),
            )
            updated += 1
    if updated:
        conn.commit()
        logger.info("Re-synced %d zip paths to match current directory contents", updated)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: connect to DB, run import. Shutdown: close DB."""
    logger.info("Starting eXoDOS Frontend backend...")
    conn = database._make_connection(config.DB_PATH)
    database.set_connection(conn)
    importer.run_on_startup(conn)
    # Resolve zip paths via authoritative !DOSmetadata.zip (99.99% accurate)
    resolver_metadata.resolve_zips_via_metadata(conn)
    # Fallback: re-sync remaining paths with normalizing resolver
    _resync_zip_paths(conn)
    # Run GameData scan in background — can take minutes on network mounts
    threading.Thread(target=scanner.run_on_startup, args=(conn,), daemon=True).start()
    # Covers: generate placeholder immediately, extract frames in background
    covers_dir = config.COVERS_DIR
    covers_dir.mkdir(parents=True, exist_ok=True)
    covers._generate_placeholder(covers_dir)
    threading.Thread(target=covers.run_on_startup, args=(conn,), daemon=True).start()
    app.state.db_conn = conn
    yield
    if conn:
        conn.close()
        logger.info("Database connection closed.")


app = FastAPI(title="eXoDOS Frontend", lifespan=lifespan)
app.include_router(games_router)
app.include_router(extras_router)
app.include_router(admin_router)
app.include_router(playlists_router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


# Serve cover images — dynamic endpoint with placeholder fallback
_covers_dir = config.COVERS_DIR
_covers_dir.mkdir(parents=True, exist_ok=True)
_placeholder_path = _covers_dir / "__placeholder.jpg"


@app.get("/covers/{filename}")
async def serve_cover(filename: str):
    """Serve a cover image, falling back to placeholder if not found."""
    file_path = _covers_dir / filename
    if file_path.is_file():
        return FileResponse(file_path, media_type="image/jpeg")
    # Serve placeholder for any missing cover
    if _placeholder_path.is_file():
        return FileResponse(_placeholder_path, media_type="image/jpeg")
    raise HTTPException(status_code=404)

# Production: serve built frontend
frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
