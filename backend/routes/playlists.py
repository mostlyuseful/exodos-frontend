"""API routes for user-created playlists."""

import uuid
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
import sqlite3

from .. import database

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


def get_db() -> sqlite3.Connection:
    conn = database.get_connection()
    if conn is None:
        raise HTTPException(status_code=503, detail="Database not initialized")
    conn.row_factory = sqlite3.Row
    return conn


@router.get("/playlists")
def list_playlists(db: sqlite3.Connection = Depends(get_db)):
    """List all user-created playlists."""
    rows = db.execute(
        "SELECT p.id, p.name, p.created_at, "
        "COUNT(pg.game_id) AS game_count "
        "FROM playlists p "
        "LEFT JOIN playlist_games pg ON pg.playlist_id = p.id "
        "GROUP BY p.id ORDER BY p.name"
    ).fetchall()
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "created_at": r["created_at"],
            "game_count": r["game_count"],
        }
        for r in rows
    ]


@router.post("/playlists")
def create_playlist(body: dict, db: sqlite3.Connection = Depends(get_db)):
    """Create a new playlist."""
    name = body.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Playlist name is required")
    playlist_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    db.execute(
        "INSERT INTO playlists (id, name, created_at) VALUES (?, ?, ?)",
        (playlist_id, name, now),
    )
    db.commit()
    return {"id": playlist_id, "name": name, "created_at": now, "game_count": 0}


@router.put("/playlists/{playlist_id}")
def rename_playlist(playlist_id: str, body: dict, db: sqlite3.Connection = Depends(get_db)):
    """Rename a playlist."""
    name = body.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Playlist name is required")
    row = db.execute(
        "SELECT id FROM playlists WHERE id = ?", (playlist_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    db.execute(
        "UPDATE playlists SET name = ? WHERE id = ?", (name, playlist_id)
    )
    db.commit()
    return {"id": playlist_id, "name": name}


@router.delete("/playlists/{playlist_id}")
def delete_playlist(playlist_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Delete a playlist and its game associations."""
    row = db.execute(
        "SELECT id FROM playlists WHERE id = ?", (playlist_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    db.execute("DELETE FROM playlist_games WHERE playlist_id = ?", (playlist_id,))
    db.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
    db.commit()
    return {"deleted": True}


@router.get("/playlists/{playlist_id}/games")
def list_playlist_games(playlist_id: str, db: sqlite3.Connection = Depends(get_db)):
    """List games in a playlist."""
    row = db.execute(
        "SELECT id, name FROM playlists WHERE id = ?", (playlist_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    rows = db.execute(
        """SELECT g.id, g.title, g.genre, g.release_date, g.developer,
                  g.is_favorite, g.community_rating, g.cover_url
           FROM playlist_games pg
           JOIN games g ON g.id = pg.game_id
           WHERE pg.playlist_id = ?
           ORDER BY g.title""",
        (playlist_id,),
    ).fetchall()
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "genre": r["genre"],
            "release_date": r["release_date"],
            "developer": r["developer"],
            "is_favorite": bool(r["is_favorite"]),
            "community_rating": r["community_rating"],
            "cover_url": r["cover_url"],
        }
        for r in rows
    ]


@router.post("/playlists/{playlist_id}/games")
def add_to_playlist(playlist_id: str, body: dict, db: sqlite3.Connection = Depends(get_db)):
    """Add a game to a playlist."""
    game_id = body.get("game_id", "")
    if not game_id:
        raise HTTPException(status_code=400, detail="game_id is required")
    # Verify playlist exists
    pl = db.execute("SELECT id FROM playlists WHERE id = ?", (playlist_id,)).fetchone()
    if pl is None:
        raise HTTPException(status_code=404, detail="Playlist not found")
    # Verify game exists
    g = db.execute("SELECT id FROM games WHERE id = ?", (game_id,)).fetchone()
    if g is None:
        raise HTTPException(status_code=404, detail="Game not found")
    now = datetime.now(timezone.utc).isoformat()
    db.execute(
        "INSERT OR IGNORE INTO playlist_games (playlist_id, game_id, added_at) VALUES (?, ?, ?)",
        (playlist_id, game_id, now),
    )
    db.commit()
    return {"added": True}


@router.delete("/playlists/{playlist_id}/games/{game_id}")
def remove_from_playlist(playlist_id: str, game_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Remove a game from a playlist."""
    db.execute(
        "DELETE FROM playlist_games WHERE playlist_id = ? AND game_id = ?",
        (playlist_id, game_id),
    )
    db.commit()
    return {"removed": True}
