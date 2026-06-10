"""Tests for the games API endpoints."""

import sqlite3

from fastapi.testclient import TestClient

from ..main import app
from .. import database as db_module


def _setup_test_db(conn: sqlite3.Connection):
    """Insert known test data into a fresh database."""
    db_module.init_db(conn)
    conn.executemany(
        """INSERT OR REPLACE INTO games
        (id, title, developer, publisher, genre, release_date,
         community_rating, community_votes, play_mode, is_favorite, play_count, description)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (
                "game-001",
                "Alpha Centauri",
                "Firaxis",
                "EA",
                "Strategy",
                "1999-02-12",
                4.8,
                42,
                "Single Player",
                0,
                0,
                "A classic 4X game.",
            ),
            (
                "game-002",
                "Zool",
                "Gremlin",
                "Gremlin",
                "Action",
                "1992-07-01",
                3.5,
                12,
                "Single Player",
                1,
                5,
                "Ninja ant platformer.",
            ),
            (
                "game-003",
                "Midnight Zone",
                None,
                None,
                "Adventure",
                None,
                None,
                None,
                None,
                0,
                0,
                None,
            ),
        ],
    )
    conn.commit()


def _make_client():
    """Create a test client with an in-memory DB."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_test_db(conn)
    db_module.set_connection(conn)
    return TestClient(app), conn


def test_list_games_default_pagination():
    """GET /api/games without params returns first page."""
    client, conn = _make_client()
    resp = client.get("/api/games")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert data["page"] == 1
    assert data["limit"] == 50
    assert data["total_pages"] == 1
    assert len(data["games"]) == 3


def test_list_games_custom_limit():
    """GET /api/games?limit=2 paginates correctly."""
    client, conn = _make_client()
    resp = client.get("/api/games?limit=2")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert data["page"] == 1
    assert len(data["games"]) == 2
    assert data["total_pages"] == 2


def test_list_games_page_2():
    """GET /api/games?page=2&limit=2 returns last game."""
    client, conn = _make_client()
    resp = client.get("/api/games?page=2&limit=2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["games"]) == 1


def test_list_games_response_fields():
    """Game list items include expected fields."""
    client, conn = _make_client()
    resp = client.get("/api/games?limit=1")
    game = resp.json()["games"][0]
    assert "id" in game
    assert "title" in game
    assert "developer" in game
    assert "publisher" in game
    assert "genre" in game
    assert "release_date" in game
    assert "community_rating" in game
    assert "play_mode" in game
    assert "is_favorite" in game
    assert "play_count" in game


def test_get_game_detail():
    """GET /api/games/:id returns full detail."""
    client, conn = _make_client()
    resp = client.get("/api/games/game-001")
    assert resp.status_code == 200
    game = resp.json()
    assert game["id"] == "game-001"
    assert game["title"] == "Alpha Centauri"
    assert game["developer"] == "Firaxis"
    assert game["description"] == "A classic 4X game."
    assert game["community_rating"] == 4.8
    assert game["community_votes"] == 42


def test_get_game_not_found():
    """GET /api/games/:id with unknown ID returns 404."""
    client, conn = _make_client()
    resp = client.get("/api/games/nonexistent")
    assert resp.status_code == 404


def test_get_game_missing_fields():
    """Game with sparse data returns nulls, not errors."""
    client, conn = _make_client()
    resp = client.get("/api/games/game-003")
    assert resp.status_code == 200
    game = resp.json()
    assert game["title"] == "Midnight Zone"
    assert game["developer"] is None
    assert game["community_rating"] is None
    assert game["description"] is None


def test_clamped_page():
    """Page < 1 returns 422 validation error."""
    client, conn = _make_client()
    resp = client.get("/api/games?page=0")
    assert resp.status_code == 422


def test_clamped_limit():
    """Limit > 200 returns 422 validation error."""
    client, conn = _make_client()
    resp = client.get("/api/games?limit=201")
    assert resp.status_code == 422
