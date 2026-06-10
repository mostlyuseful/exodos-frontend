"""
Configuration for the eXoDOS frontend backend.
All paths can be overridden via environment variables.
"""

import os
from pathlib import Path

# Default paths
DATA_DIR = Path(
    os.getenv(
        "EXODOS_DATA_DIR",
        os.path.expanduser("~/eXoDOS"),
    )
).resolve()

CACHE_DIR = Path(
    os.getenv(
        "EXODOS_CACHE_DIR",
        os.path.expanduser("~/.cache/exodos-frontend"),
    )
).resolve()

DB_PATH = Path(
    os.getenv(
        "EXODOS_DB_PATH",
        str(CACHE_DIR / "exodos.db"),
    )
).resolve()

HOST = os.getenv("EXODOS_HOST", "127.0.0.1")
PORT = int(os.getenv("EXODOS_PORT", "8000"))

# Derived paths
METADATA_ZIP = DATA_DIR / "Content" / "XODOSMetadata.zip"
XML_PATH_IN_ZIP = "xml/all/MS-DOS.xml"
GAME_ZIPS_DIR = DATA_DIR / "eXo" / "eXoDOS"
GAMEDATA_DIR = DATA_DIR / "Content" / "GameData" / "eXoDOS"
COVERS_DIR = CACHE_DIR / "covers"
