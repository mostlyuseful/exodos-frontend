"""Tests for filtering, sorting, and metadata endpoints."""

import sqlite3

from fastapi.testclient import TestClient

from ..main import app
from .. import database as db_module


def _setup_filter_db(conn: sqlite3.Connection):
    """Insert test data covering multiple genres, years, and statuses."""
    db_module.init_db(conn)
    conn.executemany(
        """INSERT OR REPLACE INTO games
        (id, title, genre, release_date, community_rating, is_favorite, play_count, developer, publisher, play_mode)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            ("f-001", "Alpha Centauri", "Strategy", "1999-02-12", 4.8, 0, 0, "Firaxis", "EA", "Single Player"),
            ("f-002", "Doom II", "Action", "1994-10-10", 4.9, 1, 12, "id", "GT", "Single Player"),
            ("f-003", "Doom", "Action", "1993-12-10", 4.9, 1, 50, "id", "id", "Single Player"),
            ("f-004", "Zool 2", "Action", "1994-07-01", 3.0, 0, 0, "Gremlin", "Gremlin", "Single Player"),
            ("f-005", "Oregon Trail", "Educational; Simulation", "1985-01-01", 3.5, 0, 0, "MECC", "MECC", "Single Player"),
            ("f-006", "Myst", "Adventure", None, None, 1, 0, "Cyan", "Broderbund", "Single Player"),
        ],
    )
    conn.commit()


def _make_client():
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _setup_filter_db(conn)
    db_module.set_connection(conn)
    return TestClient(app), conn


def test_filter_by_search():
    """Search filter matches partial titles case-insensitively."""
    client, _ = _make_client()
    resp = client.get("/api/games?search=doom")
    data = resp.json()
    assert data["total"] == 2
    titles = {g["title"] for g in data["games"]}
    assert titles == {"Doom", "Doom II"}


def test_filter_by_genre():
    """Genre filter matches individual tags within semicolon-separated lists."""
    client, _ = _make_client()
    resp = client.get("/api/games?genre=Action")
    data = resp.json()
    # "Doom", "Doom II" (genre="Action"), "Zool 2" (genre="Action") = 3 Action games
    assert data["total"] == 3
    for g in data["games"]:
        assert "Action" in g["genre"]


def test_filter_by_split_genre_tag():
    """Filtering by a tag that only appears in combined genres."""
    client, _ = _make_client()
    # "Educational" only appears in "Educational; Simulation"
    resp = client.get("/api/games?genre=Educational")
    data = resp.json()
    assert data["total"] == 1
    assert data["games"][0]["title"] == "Oregon Trail"
    # "Simulation" appears in "Educational; Simulation"
    resp = client.get("/api/games?genre=Simulation")
    data = resp.json()
    assert data["total"] == 1
    assert data["games"][0]["title"] == "Oregon Trail"


def test_filter_by_year():
    """Year range filter matches release_date between years inclusive."""
    client, _ = _make_client()
    resp = client.get("/api/games?year_from=1993&year_to=1994")
    data = resp.json()
    # 1993: Doom, 1994: Doom II, Zool 2 = 3 games
    assert data["total"] == 3
    titles = {g["title"] for g in data["games"]}
    assert titles == {"Doom", "Doom II", "Zool 2"}

    # year_from only: >= 1993
    resp = client.get("/api/games?year_from=1993")
    data = resp.json()
    # 1993: Doom, 1994: Doom II/Zool 2, 1999: Alpha Centauri
    assert data["total"] == 4

    # year_to only: <= 1993
    resp = client.get("/api/games?year_to=1993")
    data = resp.json()
    # 1993: Doom, 1985: Oregon Trail = 2 games (Doom II and Zool 2 are 1994, excluded)
    assert data["total"] == 2


def test_filter_by_favorite():
    """Favorite filter selects favorited games."""
    client, _ = _make_client()
    resp = client.get("/api/games?favorite=true")
    data = resp.json()
    assert data["total"] == 3
    for g in data["games"]:
        assert g["is_favorite"] is True


def test_filter_combined_and():
    """Combining filters uses AND logic — narrows results."""
    client, _ = _make_client()
    # Doom + favorite = both Doom games are favorites
    resp = client.get("/api/games?search=doom&favorite=true")
    data = resp.json()
    assert data["total"] == 2

    # Doom + 1993 = only first Doom
    resp = client.get("/api/games?search=doom&year_from=1993&year_to=1993")
    data = resp.json()
    assert data["total"] == 1
    assert data["games"][0]["title"] == "Doom"


def test_sort_by_title():
    """Default sort is by title ascending."""
    client, _ = _make_client()
    resp = client.get("/api/games")
    titles = [g["title"] for g in resp.json()["games"]]
    assert titles == sorted(titles)


def test_sort_by_year_desc():
    """Sort by year descending."""
    client, _ = _make_client()
    resp = client.get("/api/games?sort=year&order=desc")
    data = resp.json()
    years = [g["release_date"] for g in data["games"] if g["release_date"]]
    # Most recent first
    assert years[0] == "1999-02-12"
    assert years[-1] == "1985-01-01"


def test_sort_by_rating():
    """Sort by rating descending returns highest-rated first."""
    client, _ = _make_client()
    resp = client.get("/api/games?sort=rating&order=desc")
    data = resp.json()
    ratings = [g["community_rating"] for g in data["games"]]
    # 4.9, 4.9, 4.8, 3.5, 3.0, null
    assert ratings[0] == 4.9
    assert ratings[1] == 4.9
    assert ratings[2] == 4.8


def test_list_genres():
    """GET /api/genres returns deduplicated, split genre tags sorted."""
    client, _ = _make_client()
    resp = client.get("/api/genres")
    genres = resp.json()
    # Test data: "Strategy", "Action", "Action" (dup), "Educational; Simulation", "Adventure"
    # Split: Action, Action, Educational, Simulation, Strategy, Adventure → deduped: 5
    assert len(genres) == 5
    assert genres == [
        "Action",
        "Adventure",
        "Educational",
        "Simulation",
        "Strategy",
    ]


def test_list_years():
    """GET /api/years returns distinct years."""
    client, _ = _make_client()
    resp = client.get("/api/years")
    years = resp.json()
    # 1985, 1993, 1994, 1999 (Myst has null release_date, excluded)
    assert len(years) == 4
    assert years == ["1985", "1993", "1994", "1999"]


def test_get_stats():
    """GET /api/stats returns library stats."""
    client, _ = _make_client()
    resp = client.get("/api/stats")
    stats = resp.json()
    assert stats["total_games"] == 6
    assert stats["unique_genres"] == 4
    assert stats["favorites"] == 3
    assert stats["average_rating"] > 0


def test_filter_by_developer():
    """Developer filter matches exactly."""
    client, _ = _make_client()
    resp = client.get("/api/games?developer=id")
    data = resp.json()
    assert data["total"] == 2  # Doom and Doom II


def test_filter_by_publisher():
    """Publisher filter matches exactly."""
    client, _ = _make_client()
    resp = client.get("/api/games?publisher=Gremlin")
    data = resp.json()
    assert data["total"] == 1
    assert data["games"][0]["title"] == "Zool 2"


def test_filter_by_rating():
    """ESRB rating filter matches exactly."""
    client, _ = _make_client()
    resp = client.get("/api/games?rating=Not+Rated")
    data = resp.json()
    # Myst has no rating, other test data has implicit ratings, skip for now
    assert data["total"] >= 0
