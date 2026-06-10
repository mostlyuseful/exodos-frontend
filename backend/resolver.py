"""
Title-to-filename matching with normalization for eXoDOS naming conventions.

Handles the gap between LaunchBox/DB titles and filesystem-safe zip filenames:
  DB: "The 11th Hour"        →  Zip: "11th Hour, The (1995).zip"
  DB: "007: Licence to Kill" →  Zip: "007 - Licence to Kill (1989).zip"
  DB: "1,000 Miler"          →  Zip: "1000 Miler (1987).zip"
  DB: "Fifteen Puzzle"       →  Zip: "15 Puzzle, The (1982).zip"
"""

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

# Regex to strip " (YYYY).zip" suffix from filenames
YEAR_SUFFIX = re.compile(r"\s*\(\d{4}\)\.zip$", re.IGNORECASE)
# Regex to strip " (YYYY)" suffix (no .zip) from DB titles
YEAR_PAREN = re.compile(r"\s*\(\d{4}\)$", re.IGNORECASE)

# Patterns for title normalization
_RE_ARTICLE_PREFIX = re.compile(r"^(the|a|an|la|le|les|el|los|las|das|der|die)\s+", re.IGNORECASE)
_RE_ARTICLE_SUFFIX = re.compile(r",\s+(the|a|an|la|le|les|el|los|las|das|der|die)$", re.IGNORECASE)
# French/Spanish abbreviated articles: L', D', Un', Qu'
_RE_ABBREV_ARTICLE = re.compile(r"^(l'|d'|un'|qu')", re.IGNORECASE)
_RE_ABBREV_ARTICLE_SUFFIX = re.compile(r",\s+(l'|d'|un'|qu')$", re.IGNORECASE)

# Single-letter-dot abbreviations: A.D., St., vs., etc.
_RE_DOTTED_ABBREV = re.compile(r"\b([A-Za-z])\.([A-Za-z])\.?")
# Hyphen between digit and letter: 3-D → 3D, AV-8B → AV8B
# Also handle word-word hyphens: off-road → offroad
_RE_HYPHEN_JOIN = re.compile(r"(\w)-(\w)")

# Common abbreviation expansions
_ABBREV_MAP = {
    "st": "street",
    "ave": "avenue",
    "rd": "road",
    "dr": "drive",
    "blvd": "boulevard",
    "mt": "mount",
    "vs": "versus",
}
_RE_PUNCTUATION = re.compile(r"[:;,.!?'\-\u2013\u2014()\[\]_]+")
_RE_WHITESPACE = re.compile(r"\s+")
_RE_ROMAN_NUMERALS = re.compile(
    r"\bM{0,4}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})\b"
)

# Numbers that appear as words in DB titles
_NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
    "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "eleven": "11", "twelve": "12", "thirteen": "13", "fourteen": "14",
    "fifteen": "15", "sixteen": "16", "seventeen": "17", "eighteen": "18",
    "nineteen": "19", "twenty": "20",
}


def _normalize(s: str) -> str:
    """Normalize a title for comparison purposes."""
    # Handle ", The" → move to front: "11th Hour, The" → "the 11th hour"
    m = _RE_ARTICLE_SUFFIX.search(s)
    if m:
        s = m.group(1).lower() + " " + s[: m.start()].strip()
    # Handle ", L'" French abbreviated article suffix: "Affaire Morlov, L'" → "l'affaire morlov"
    m = _RE_ABBREV_ARTICLE_SUFFIX.search(s)
    if m:
        s = m.group(1).lower() + s[: m.start()].strip()
    # Strip year suffix from DB titles too: "Armada (1989)" → "Armada"
    s = YEAR_PAREN.sub("", s)
    # Strip commas from numbers before punctuation handling: "1,000" → "1000"
    s = re.sub(r"(\d),(\d)", r"\1\2", s)
    # Normalize ampersand ↔ "and"
    s = s.replace("&", " and ")
    # Strip hyphens between word chars: 3-D → 3D, off-road → offroad
    s = _RE_HYPHEN_JOIN.sub(r"\1\2", s)
    # Merge dotted abbreviations before punctuation strips the dots: A.D. → AD, St. → St
    s = _RE_DOTTED_ABBREV.sub(r"\1\2", s)
    # Strip leading abbreviated articles (L', D', etc.)
    s = _RE_ABBREV_ARTICLE.sub("", s)
    # Strip leading article
    s = _RE_ARTICLE_PREFIX.sub("", s)
    # Replace punctuation with spaces
    s = _RE_PUNCTUATION.sub(" ", s)
    # Collapse whitespace and lowercase
    s = _RE_WHITESPACE.sub(" ", s).strip().lower()
    # Expand common abbreviations: St → street (only whole-word tokens)
    parts = s.split()
    parts = [_ABBREV_MAP.get(p, p) for p in parts]
    s = " ".join(parts)
    return s


def filename_to_title(zip_name: str) -> str | None:
    """Extract the game title from a zip filename, stripping the year suffix."""
    m = YEAR_SUFFIX.search(zip_name)
    if m:
        return zip_name[: m.start()]
    # Fallback: strip .zip extension
    if zip_name.lower().endswith(".zip"):
        return zip_name[:-4]
    return None


def build_title_map(db_titles: list[str], zip_files: list[Path]) -> dict[str, Path]:
    """
    Build a mapping from DB title → zip Path using normalized matching.

    Strategy (tried in order):
    1. Exact match of zip title against DB title
    2. Normalized match of zip title against normalized DB title
    """
    # Pre-compute normalized DB titles
    norm_db: dict[str, str] = {}
    for t in db_titles:
        n = _normalize(t)
        if n not in norm_db:
            norm_db[n] = t
        # Store both the original and normalized as lookup keys
        norm_db[t.lower()] = t

    result: dict[str, Path] = {}
    unmatched: list[str] = []

    for zip_path in zip_files:
        zip_title = filename_to_title(zip_path.name)
        if zip_title is None:
            continue

        # Strategy 1: exact match
        db_title = norm_db.get(zip_title.lower())
        if db_title is None:
            # Strategy 2: normalized match
            norm_zip = _normalize(zip_title)
            db_title = norm_db.get(norm_zip)

        if db_title is not None:
            result[db_title] = zip_path
        else:
            unmatched.append(zip_title)

    if unmatched:
        logger.debug(
            "Unmatched titles (%d of %d): %s",
            len(unmatched),
            len(zip_files),
            unmatched[:10] if len(unmatched) > 10 else unmatched,
        )

    return result


def resolve_game_zips(data_dir: Path, db_titles: list[str]) -> dict[str, Path]:
    """Scan eXo/eXoDOS/ for game zips, return {title: path} map."""
    games_dir = data_dir / "eXo" / "eXoDOS"
    if not games_dir.is_dir():
        logger.warning("Game zips directory not found: %s", games_dir)
        return {}
    zip_files = sorted(games_dir.glob("*.zip"))
    logger.info("Resolving %d game zips...", len(zip_files))
    title_map = build_title_map(db_titles, zip_files)
    logger.info("Resolved %d/%d game zips to titles", len(title_map), len(db_titles))
    return title_map


def resolve_gamedata_zips(gamedata_dir: Path, db_titles: list[str]) -> dict[str, Path]:
    """Scan a GameData/eXoDOS directory for extras zips, return {title: path} map."""
    if not gamedata_dir.is_dir():
        logger.warning("GameData directory not found: %s", gamedata_dir)
        return {}
    zip_files = sorted(gamedata_dir.glob("*.zip"))
    logger.info("Resolving %d GameData zips...", len(zip_files))
    title_map = build_title_map(db_titles, zip_files)
    logger.info("Resolved %d/%d GameData zips to titles", len(title_map), len(db_titles))
    return title_map
