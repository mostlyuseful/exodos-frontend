"""Tests for the LaunchBox XML importer."""
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from ..importer import parse_game, import_xml, needs_import, FIELD_MAP


def test_parse_game_maps_all_fields(sample_xml):
    """Parse the first Game from sample XML and verify field mapping."""
    root = ET.fromstring(sample_xml)
    game_elem = root.find("Game")
    assert game_elem is not None

    row = parse_game(game_elem, Path("/tmp/fake_data"))

    # Check key scalar fields
    assert row["id"] == "a89d86fd-9758-40b6-ac8d-4ebec480c227"
    assert row["title"] == "Test Game One"
    assert row["developer"] == "Test Dev"
    assert row["publisher"] == "Test Publisher"
    assert row["genre"] == "Action; Racing & Driving"
    assert row["release_date"] == "1995-01-01"
    assert row["community_rating"] == 4.5
    assert row["community_votes"] == 10
    assert row["play_mode"] == "Single Player"
    assert row["max_players"] == 1
    assert row["description"] == "This is a test description."
    assert row["series"] == "Test Series"
    assert row["database_id"] == 12345
    assert row["rating"] == "E - Everyone"
    assert row["source"] == "Commercial"
    assert row["platform"] == "MS-DOS"

    # Check booleans
    assert row["is_favorite"] == 0  # Favorite not imported from XML
    assert row["is_broken"] == 0
    assert row["is_hidden"] == 0
    assert row["is_completed"] == 0

    # Check play stats
    assert row["play_count"] == 5
    assert row["play_time"] == 60

    # Check computed path
    assert row["game_zip_path"] is None  # set to None by parse_game, resolved later


def test_parse_game_missing_optional_fields():
    """Game with missing optional fields should get sensible defaults."""
    xml = """<Game>
        <ID>abc-123</ID>
        <Title>Minimal Game</Title>
        <Platform>MS-DOS</Platform>
        <ReleaseDate>2000-01-01T00:00:00-06:00</ReleaseDate>
        <Favorite>false</Favorite>
        <PlayCount>0</PlayCount>
        <PlayTime>0</PlayTime>
        <Broken>false</Broken>
        <Hide>false</Hide>
        <Completed>false</Completed>
    </Game>"""
    elem = ET.fromstring(xml)
    row = parse_game(elem, Path("/tmp/data"))

    assert row["id"] == "abc-123"
    assert row["title"] == "Minimal Game"
    assert row["developer"] is None
    assert row["publisher"] is None
    assert row["genre"] is None
    assert row["community_rating"] is None
    assert row["description"] is None
    assert row["is_favorite"] == 0


def test_parse_bool_edge_cases():
    """Bool parser handles various inputs."""
    from ..importer import _parse_bool

    assert _parse_bool("true") == 1
    assert _parse_bool("false") == 0
    assert _parse_bool("True") == 1
    assert _parse_bool("FALSE") == 0
    assert _parse_bool("") == 0
    assert _parse_bool(None) == 0
    assert _parse_bool("   true   ") == 1


def test_parse_date_formats():
    """Date parser handles various formats."""
    from ..importer import _parse_date

    assert _parse_date("1995-01-01T00:00:00-06:00") == "1995-01-01"
    assert _parse_date("1999-12-25T12:34:56+00:00") == "1999-12-25"
    assert _parse_date(None) is None
    assert _parse_date("") is None


def test_import_into_db(tmp_db, sample_xml, tmp_data_dir):
    """Full import flow: write XML to a dummy zip, import, verify DB rows."""
    tmp_data = Path(tmp_data_dir)

    # Create a fake metadata zip
    zip_path = tmp_data / "Content" / "XODOSMetadata.zip"
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("xml/all/MS-DOS.xml", sample_xml)

    # Create the game zip files (just empty files to exist)
    games_dir = tmp_data / "eXo" / "eXoDOS"
    games_dir.mkdir(parents=True, exist_ok=True)
    (games_dir / "Test Game One.zip").touch()
    (games_dir / "Game Two.zip").touch()
    (games_dir / "Broken Game.zip").touch()

    # Run import
    count = import_xml(tmp_db, tmp_data, zip_path)
    assert count == 3

    # Verify records
    rows = tmp_db.execute(
        "SELECT id, title, genre, is_favorite, release_date FROM games ORDER BY title"
    ).fetchall()

    assert len(rows) == 3
    assert rows[0]["title"] == "Broken Game"
    assert rows[1]["title"] == "Game Two"
    assert rows[2]["title"] == "Test Game One"

    assert rows[2]["genre"] == "Action; Racing & Driving"
    assert rows[2]["is_favorite"] == 0  # Favorite not imported from XML
    assert rows[2]["release_date"] == "1995-01-01"


def test_needs_import_empty_db(tmp_db, tmp_data_dir):
    """Empty DB should require import."""
    assert needs_import(tmp_db, Path(tmp_data_dir) / "fake.zip")


def test_needs_import_has_data(tmp_db, sample_xml, tmp_data_dir):
    """DB with data and no XML change should skip import."""
    # Import first
    tmp_data = Path(tmp_data_dir)
    zip_path = tmp_data / "Content" / "XODOSMetadata.zip"
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("xml/all/MS-DOS.xml", sample_xml)

    import_xml(tmp_db, tmp_data, zip_path)
    assert not needs_import(tmp_db, zip_path)
