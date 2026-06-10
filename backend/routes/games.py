"""API routes for games: listing, detail, launch, metadata."""

import logging
import math
import sqlite3
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends

from .. import database, launcher
from ..models import GameListItem, GameDetail, GameListResponse, GameUpdate, ExtraItem

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")


def get_db() -> sqlite3.Connection:
    """Dependency: return the current database connection."""
    conn = database.get_connection()
    if conn is None:
        raise HTTPException(status_code=503, detail="Database not initialized")
    conn.row_factory = sqlite3.Row
    return conn


ORDER_COLUMNS = {
    "title": "title",
    "year": "release_date",
    "rating": "community_rating",
}


def _row_to_list_item(row: sqlite3.Row) -> GameListItem:
    cover_file = f"{row['id']}.jpg"
    return GameListItem(
        id=row["id"],
        title=row["title"],
        developer=row["developer"],
        publisher=row["publisher"],
        genre=row["genre"],
        release_date=row["release_date"],
        community_rating=row["community_rating"],
        community_votes=row["community_votes"],
        play_mode=row["play_mode"],
        is_favorite=bool(row["is_favorite"]),
        play_count=row["play_count"],
        cover_url=f"/covers/{cover_file}",
    )


def _row_to_detail(row: sqlite3.Row) -> GameDetail:
    return GameDetail(
        id=row["id"],
        title=row["title"],
        developer=row["developer"],
        publisher=row["publisher"],
        genre=row["genre"],
        release_date=row["release_date"],
        community_rating=row["community_rating"],
        community_votes=row["community_votes"],
        play_mode=row["play_mode"],
        is_favorite=bool(row["is_favorite"]),
        play_count=row["play_count"],
        database_id=row["database_id"],
        sort_title=row["sort_title"],
        platform=row["platform"],
        series=row["series"],
        source=row["source"],
        release_type=row["release_type"],
        rating=row["rating"],
        max_players=row["max_players"],
        description=row["description"],
        video_url=row["video_url"],
        wikipedia_url=row["wikipedia_url"],
        manual_path=row["manual_path"],
        application_path=row["application_path"],
        root_folder=row["root_folder"],
        status=row["status"],
        clone_of=row["clone_of"],
        region=row["region"],
        version=row["version"],
        is_broken=bool(row["is_broken"]),
        is_hidden=bool(row["is_hidden"]),
        is_completed=bool(row["is_completed"]),
        play_time=row["play_time"],
        last_played=row["last_played"],
        game_zip_path=row["game_zip_path"],
        cover_url=f"/covers/{row['id']}.jpg",
    )


@router.get("/games", response_model=GameListResponse)
def list_games(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=0, le=200),
    search: Optional[str] = Query(default=None, description="Case-insensitive text search on title"),
    genre: Optional[str] = Query(default=None, description="Match individual genre tag in semicolon list"),
    year_from: Optional[int] = Query(default=None, description="Filter by release year >= (YYYY)"),
    year_to: Optional[int] = Query(default=None, description="Filter by release year <= (YYYY)"),
    favorite: Optional[bool] = Query(default=None, description="Filter by favorite status"),
    developer: Optional[str] = Query(default=None, description="Exact match on developer column"),
    publisher: Optional[str] = Query(default=None, description="Exact match on publisher column"),
    rating: Optional[str] = Query(default=None, description="Exact match on ESRB rating"),
    series: Optional[str] = Query(default=None, description="Match individual series tag in semicolon list"),
    playlist: Optional[str] = Query(default=None, description="Match individual playlist tag in semicolon list"),
    playlist_id: Optional[str] = Query(default=None, description="Filter by user playlist ID"),
    sort: Optional[str] = Query(default="title", description="Sort column: title, year, rating"),
    order: Optional[str] = Query(default="asc", description="Sort order: asc or desc"),
    db: sqlite3.Connection = Depends(get_db),
):
    """List games with pagination, filtering, and sorting."""
    # Build WHERE clause dynamically
    where_clauses: list[str] = []
    params: list = []

    if search:
        where_clauses.append("title LIKE ?")
        params.append(f"%{search}%")

    if genre:
        # Match individual genre tags within semicolon-separated lists.
        # "Action" matches "Action", "Action; Adventure", "Action; Strategy", etc.
        where_clauses.append("('; ' || genre || ';') LIKE ('%; ' || ? || ';%')")
        params.append(genre)

    if year_from is not None and year_to is not None:
        where_clauses.append("CAST(substr(release_date, 1, 4) AS INTEGER) BETWEEN ? AND ?")
        params.append(year_from)
        params.append(year_to)
    elif year_from is not None:
        where_clauses.append("CAST(substr(release_date, 1, 4) AS INTEGER) >= ?")
        params.append(year_from)
    elif year_to is not None:
        where_clauses.append("CAST(substr(release_date, 1, 4) AS INTEGER) <= ?")
        params.append(year_to)

    if favorite is not None:
        where_clauses.append("is_favorite = ?")
        params.append(1 if favorite else 0)

    if developer:
        where_clauses.append("developer = ?")
        params.append(developer)

    if publisher:
        where_clauses.append("publisher = ?")
        params.append(publisher)

    if rating:
        where_clauses.append("rating = ?")
        params.append(rating)

    if series:
        # Match individual series tags within semicolon-separated lists
        where_clauses.append("('; ' || series || ';') LIKE ('%; ' || ? || ';%')")
        params.append(series)

    if playlist:
        where_clauses.append("('; ' || series || ';') LIKE ('%; ' || ? || ';%')")
        params.append(f"Playlist: {playlist}")

    if playlist_id:
        where_clauses.append(
            "id IN (SELECT game_id FROM playlist_games WHERE playlist_id = ?)"
        )
        params.append(playlist_id)

    where_sql = ""
    if where_clauses:
        where_sql = "WHERE " + " AND ".join(where_clauses)

    # Count matching rows
    count_sql = f"SELECT COUNT(*) AS cnt FROM games {where_sql}"
    total = db.execute(count_sql, params).fetchone()["cnt"]

    # Validate sort column
    sort_col = ORDER_COLUMNS.get(sort, "title")
    sort_dir = "DESC" if order and order.lower() == "desc" else "ASC"

    offset = (page - 1) * (limit or 0)

    if limit == 0:
        rows = db.execute(
            f"SELECT * FROM games {where_sql} ORDER BY {sort_col} {sort_dir}",
            params,
        ).fetchall()
    else:
        query_sql = (
            f"SELECT * FROM games {where_sql} "
            f"ORDER BY {sort_col} {sort_dir} LIMIT ? OFFSET ?"
        )
        rows = db.execute(query_sql, params + [limit, offset]).fetchall()

    games = [_row_to_list_item(r) for r in rows]
    if limit == 0:
        total_pages = 1 if total > 0 else 0
    else:
        total_pages = math.ceil(total / limit) if total > 0 else 0

    return GameListResponse(
        games=games,
        total=total,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


@router.get("/games/{game_id}", response_model=GameDetail)
def get_game(game_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Get a single game by ID."""
    row = db.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Game not found")

    detail = _row_to_detail(row)

    # Attach extras
    extra_rows = db.execute(
        "SELECT extra_type, file_path FROM game_extras WHERE game_id = ?",
        (game_id,),
    ).fetchall()
    detail.extras = [ExtraItem(type=r["extra_type"], path=r["file_path"]) for r in extra_rows]

    # Attach playlist membership
    pl_rows = db.execute(
        "SELECT playlist_id FROM playlist_games WHERE game_id = ?",
        (game_id,),
    ).fetchall()
    detail.playlist_ids = [r["playlist_id"] for r in pl_rows]

    return detail


@router.post("/games/{game_id}/launch")
def launch_game(game_id: str, db: sqlite3.Connection = Depends(get_db)):
    """Launch a game via dosbox-pure-unleashed."""
    row = db.execute("SELECT id, title, game_zip_path FROM games WHERE id = ?", (game_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Game not found")

    zip_path = row["game_zip_path"]
    if not zip_path:
        raise HTTPException(status_code=404, detail="Game files not found")

    try:
        proc = launcher.launch_game(zip_path)
    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail=f"Game files not found: {zip_path}",
        )

    if proc is None:
        raise HTTPException(
            status_code=500,
            detail=f"dosbox-pure-unleashed not found at {launcher.DOSBOX_BIN}",
        )

    launcher.record_play(db, game_id)
    return {"status": "launched", "game_id": game_id}


@router.patch("/games/{game_id}")
def update_game(
    game_id: str,
    body: GameUpdate,
    db: sqlite3.Connection = Depends(get_db),
):
    """Update mutable game fields (favorite toggle, etc.)."""
    row = db.execute("SELECT id FROM games WHERE id = ?", (game_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Game not found")

    if body.favorite is not None:
        db.execute(
            "UPDATE games SET is_favorite = ? WHERE id = ?",
            (1 if body.favorite else 0, game_id),
        )
        db.commit()

    return {"status": "updated", "game_id": game_id}


@router.get("/genres")
def list_genres(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct individual genre tags for the filter dropdown.

    Splits semicolon-separated genre strings (e.g. "Action; Adventure") into
    individual tags, deduplicates, and returns them sorted.
    """
    rows = db.execute(
        "SELECT DISTINCT genre FROM games WHERE genre IS NOT NULL AND genre != '' ORDER BY genre"
    ).fetchall()
    tags: set[str] = set()
    for r in rows:
        for tag in r["genre"].split(";"):
            tag = tag.strip()
            if tag:
                tags.add(tag)
    return sorted(tags)


@router.get("/years")
def list_years(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct release years for the filter dropdown."""
    rows = db.execute(
        "SELECT DISTINCT substr(release_date, 1, 4) AS year FROM games "
        "WHERE release_date IS NOT NULL AND release_date != '' ORDER BY year"
    ).fetchall()
    return [r["year"] for r in rows]


@router.get("/developers")
def list_developers(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct developers for the filter dropdown."""
    rows = db.execute(
        "SELECT DISTINCT developer FROM games WHERE developer IS NOT NULL AND developer != '' ORDER BY developer"
    ).fetchall()
    return [r["developer"] for r in rows]


@router.get("/publishers")
def list_publishers(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct publishers for the filter dropdown."""
    rows = db.execute(
        "SELECT DISTINCT publisher FROM games WHERE publisher IS NOT NULL AND publisher != '' ORDER BY publisher"
    ).fetchall()
    return [r["publisher"] for r in rows]


@router.get("/ratings")
def list_ratings(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct ESRB ratings for the filter dropdown."""
    rows = db.execute(
        "SELECT DISTINCT rating FROM games WHERE rating IS NOT NULL AND rating != '' ORDER BY rating"
    ).fetchall()
    return [r["rating"] for r in rows]


@router.get("/series")
def list_series(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct individual series tags (excluding Playlist: tags)."""
    rows = db.execute(
        "SELECT DISTINCT series FROM games WHERE series IS NOT NULL AND series != '' ORDER BY series"
    ).fetchall()
    tags: set[str] = set()
    for r in rows:
        for tag in r["series"].split(";"):
            tag = tag.strip()
            if tag and not tag.lower().startswith("playlist:"):
                tags.add(tag)
    return sorted(tags)


@router.get("/playlist-tags")
def list_playlist_tags(db: sqlite3.Connection = Depends(get_db)):
    """List all distinct playlist tags from eXoDOS metadata (starting with 'Playlist:')."""
    rows = db.execute(
        "SELECT DISTINCT series FROM games WHERE series IS NOT NULL AND series != '' ORDER BY series"
    ).fetchall()
    tags: set[str] = set()
    for r in rows:
        for tag in r["series"].split(";"):
            tag = tag.strip()
            if tag and tag.lower().startswith("playlist:"):
                tags.add(tag[9:].strip())  # strip "Playlist: " prefix
    return sorted(tags)


@router.get("/stats")
def get_stats(db: sqlite3.Connection = Depends(get_db)):
    """Library statistics."""
    total = db.execute("SELECT COUNT(*) AS cnt FROM games").fetchone()["cnt"]
    genre_count = db.execute(
        "SELECT COUNT(DISTINCT genre) AS cnt FROM games WHERE genre IS NOT NULL AND genre != ''"
    ).fetchone()["cnt"]
    avg_rating = db.execute(
        "SELECT AVG(community_rating) AS avg FROM games WHERE community_rating > 0"
    ).fetchone()["avg"]
    favorites = db.execute(
        "SELECT COUNT(*) AS cnt FROM games WHERE is_favorite = 1"
    ).fetchone()["cnt"]

    return {
        "total_games": total,
        "unique_genres": genre_count,
        "average_rating": round(avg_rating, 2) if avg_rating else 0,
        "favorites": favorites,
    }
