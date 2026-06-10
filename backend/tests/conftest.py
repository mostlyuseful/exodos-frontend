"""Pytest fixtures for backend tests."""
import sqlite3
import tempfile
from pathlib import Path

import pytest

from .. import database as db_module
from .. import config


@pytest.fixture
def tmp_data_dir():
    """Create a temporary data directory mimicking the eXoDOS structure."""
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        # Create required subdirs
        (td_path / "eXo" / "eXoDOS").mkdir(parents=True)
        (td_path / "Content").mkdir(parents=True)
        yield td_path


@pytest.fixture
def tmp_db():
    """Create a temporary SQLite database with schema."""
    db_path = Path(tempfile.mktemp(suffix=".db"))
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    db_module.init_db(conn)
    yield conn
    conn.close()
    db_path.unlink(missing_ok=True)


@pytest.fixture
def sample_xml():
    """Minimal LaunchBox XML with 3 games for testing."""
    return """<?xml version="1.0" standalone="yes"?>
<LaunchBox>
  <Game>
    <ApplicationPath>eXo\\eXoDOS\\!dos\\Test1\\Test Game.bat</ApplicationPath>
    <DateAdded>2018-06-11T17:30:59.8282957-05:00</DateAdded>
    <DateModified>2023-11-06T09:51:53.2195277-06:00</DateModified>
    <Developer>Test Dev</Developer>
    <Favorite>true</Favorite>
    <ID>a89d86fd-9758-40b6-ac8d-4ebec480c227</ID>
    <Notes>This is a test description.</Notes>
    <Platform>MS-DOS</Platform>
    <Publisher>Test Publisher</Publisher>
    <ReleaseDate>1995-01-01T00:00:00-06:00</ReleaseDate>
    <Source>Commercial</Source>
    <CommunityStarRating>4.5</CommunityStarRating>
    <CommunityStarRatingTotalVotes>10</CommunityStarRatingTotalVotes>
    <Title>Test Game One</Title>
    <Genre>Action; Racing &amp; Driving</Genre>
    <PlayMode>Single Player</PlayMode>
    <MaxPlayers>1</MaxPlayers>
    <Series>Test Series</Series>
    <DatabaseID>12345</DatabaseID>
    <Rating>E - Everyone</Rating>
    <PlayCount>5</PlayCount>
    <PlayTime>60</PlayTime>
    <Broken>false</Broken>
    <Hide>false</Hide>
    <Completed>false</Completed>
  </Game>
  <Game>
    <ApplicationPath>eXo\\eXoDOS\\!dos\\Test2\\Game Two.bat</ApplicationPath>
    <Favorite>false</Favorite>
    <ID>bbb22222-1111-1111-1111-111111111111</ID>
    <Platform>MS-DOS</Platform>
    <ReleaseDate>1987-03-15T00:00:00-06:00</ReleaseDate>
    <CommunityStarRating>3.0</CommunityStarRating>
    <CommunityStarRatingTotalVotes>5</CommunityStarRatingTotalVotes>
    <Title>Game Two</Title>
    <Genre>Adventure</Genre>
    <PlayMode>Single Player</PlayMode>
    <DatabaseID>67890</DatabaseID>
    <PlayCount>0</PlayCount>
    <PlayTime>0</PlayTime>
    <Broken>false</Broken>
    <Hide>false</Hide>
    <Completed>false</Completed>
  </Game>
  <Game>
    <ApplicationPath>eXo\\eXoDOS\\!dos\\Test3\\Broken Game.bat</ApplicationPath>
    <Favorite>false</Favorite>
    <ID>ccc33333-1111-1111-1111-111111111111</ID>
    <Platform>MS-DOS</Platform>
    <ReleaseDate>1999-12-01T00:00:00-06:00</ReleaseDate>
    <CommunityStarRating>0</CommunityStarRating>
    <CommunityStarRatingTotalVotes>0</CommunityStarRatingTotalVotes>
    <Title>Broken Game</Title>
    <Genre>Strategy</Genre>
    <Developer>Evil Corp</Developer>
    <Publisher>Shady Inc.</Publisher>
    <PlayMode>Multiplayer</PlayMode>
    <MaxPlayers>4</MaxPlayers>
    <Broken>true</Broken>
    <Hide>true</Hide>
    <Completed>true</Completed>
    <PlayCount>0</PlayCount>
    <PlayTime>0</PlayTime>
  </Game>
</LaunchBox>"""
