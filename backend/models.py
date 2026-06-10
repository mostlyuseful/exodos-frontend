"""Pydantic models for API request/response serialization."""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel


class GameListItem(BaseModel):
    """Fields returned in the game list (paginated)."""

    id: str
    title: str
    developer: Optional[str] = None
    publisher: Optional[str] = None
    genre: Optional[str] = None
    release_date: Optional[str] = None
    community_rating: Optional[float] = None
    community_votes: Optional[int] = None
    play_mode: Optional[str] = None
    is_favorite: bool = False
    play_count: int = 0
    cover_url: Optional[str] = None

    model_config = {"from_attributes": True}


class GameDetail(GameListItem):
    """Full game detail — includes everything from the list plus extra fields."""

    database_id: Optional[int] = None
    sort_title: Optional[str] = None
    platform: Optional[str] = None
    series: Optional[str] = None
    source: Optional[str] = None
    release_type: Optional[str] = None
    rating: Optional[str] = None
    max_players: Optional[int] = None
    description: Optional[str] = None
    video_url: Optional[str] = None
    wikipedia_url: Optional[str] = None
    manual_path: Optional[str] = None
    application_path: Optional[str] = None
    root_folder: Optional[str] = None
    status: Optional[str] = None
    clone_of: Optional[str] = None
    region: Optional[str] = None
    version: Optional[str] = None
    is_broken: bool = False
    is_hidden: bool = False
    is_completed: bool = False
    play_time: int = 0
    last_played: Optional[str] = None
    game_zip_path: Optional[str] = None
    extras: list[ExtraItem] = []
    playlist_ids: list[str] = []


class GameListResponse(BaseModel):
    """Paginated list of games."""

    games: list[GameListItem]
    total: int
    page: int
    limit: int
    total_pages: int


class GameUpdate(BaseModel):
    """Fields that can be updated via PATCH."""

    favorite: Optional[bool] = None


class ExtraItem(BaseModel):
    """A game extra (video, manual, music)."""

    type: str
    path: str
