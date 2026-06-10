# eXoDOS Linux Frontend — Specification

> Single-user desktop frontend for browsing the eXoDOS library on Linux,
> with Dosbox Pure Unleashed as the game launcher.

---

## 1. Summary

A web-based desktop application (Python FastAPI backend + Vite React frontend)
that lets a single user browse, filter, and launch DOS games from a local
eXoDOS collection. Extras like manuals and videos are surfaced per game.
Game cover images are extracted from local video files; online enrichment
from the LaunchBox Games Database is a deferred stretch goal.

---

## 2. Goals

1. Browse 7,634 DOS games in a responsive **Gallery** grid (Steam/GOG-like
   cover layout).
2. **Table** view with sortable columns: Title, Year, Genre, Developer,
   Community Rating, Favorite toggle.
3. **Detail** view showing cover art, all metadata, long description,
   and available extras (manual, video).
4. **Launch** any game via `dosbox-pure-unleashed` with one click.
5. **Filter** by name (fuzzy text), genre, year, and favorite status.
6. Extract a cover frame from the game's video (if present) using `ffmpeg`.
7. Store metadata in a local SQLite database; parse the authoritative
   LaunchBox XML once after collection updates.
8. Keep user mutable state (favorites, play count, last played) in SQLite.

---

## 3. Non-Goals

- No multi-user or LAN sharing — strictly single-user local app.
- No web deployment — backend binds to `localhost` only.
- No SSR or SEO — plain SPA served by the backend.
- No DOSBox emulation tuning — DB Pure handles it.
- No import of plugins, badges, or the official LaunchBox Windows frontend.
- No gamification / achievements / cloud sync.
- No scraping MobyGames (ToS-restrictive).

---

## 4. Users / Actors

- **Single local user** — wants to browse their eXoDOS collection, read
  game descriptions, view covers and extras, and launch games quickly.

---

## 5. Core Workflows

### 5.1 First Run

1. User runs the wrapper script (`./run.sh`).
2. Backend starts, detects missing SQLite DB or stale XML.
3. Parses `XODOSMetadata.zip` → `xml/all/MS-DOS.xml` (7,634 `<Game>` entries).
4. Writes parsed data to `games` table in SQLite.
5. Indexes available extras by scanning the `Content/GameData/eXoDOS/`
   directory for per-game zip files (videos, manuals, music).
6. Extracts cover frames from videos via `ffmpeg` and caches them locally.
   Games without videos get a gray placeholder.
7. Starts serving the frontend.

### 5.2 Gallery Browsing

1. Frontend fetches `/api/games?page=1&limit=50`.
2. Displays a responsive grid of cover images.
3. Infinite scroll or "load more" fetches subsequent pages.
4. Clicking a cover navigates to the Detail view.
5. A "Play" icon on hover launches the game directly.
6. Filters (sidebar or top bar) refine the query; results update immediately.

### 5.3 Table Browsing

1. Frontend fetches `/api/games?page=1&limit=50&view=table`.
2. Renders Title, Year, Genre, Developer, Rating, Favorite columns.
3. Column headers are clickable to sort ascending/descending.
4. Clicking a row navigates to Detail view.
5. Play button per row launches directly.

### 5.4 Detail View

1. Frontend fetches `/api/games/<id>`.
2. Renders cover art, title, developer, publisher, year, genre,
   community rating, play mode, series.
3. Renders the full `Notes` (description) text.
4. Lists available extras: "Video", "Manual", "Music" — clickable
   to open in the OS default handler.
5. "Launch" or "Play" button starts the game.

### 5.5 Launching a Game

1. Frontend calls `POST /api/games/<id>/launch`.
2. Backend spawns `dosbox-pure-unleashed "<zip-path>"` as a detached subprocess.
3. On success, the frontend increments the local play count display.
4. On failure, backend logs the error and returns it; frontend shows a toast
   notification ("Failed to launch: <reason>").

### 5.6 Filtering

1. Filters are applied via query params: `?search=doom&year=1995&genre=Action&favorite=true`.
2. Backend builds a SQLite `WHERE` clause with AND across fields.
3. Text search is fuzzy (SQLite LIKE with `%term%`).
4. Genre and Year filters use exact match on the parsed Genre/Year columns.

---

## 6. Functional Requirements

| ID     | Description |
|--------|-------------|
| FR-01  | On first run (or when XML is newer), parse `xml/all/MS-DOS.xml` into an SQLite `games` table. |
| FR-02  | Each game record includes: Title, Developer, Publisher, Genre, ReleaseDate, CommunityStarRating, Notes, PlayMode, Series, Rating, VideoUrl, WikipediaURL, ManualPath, DatabaseID, Source, ReleaseType, MaxPlayers, and the parsed zip/file paths. |
| FR-03  | Scan `Content/GameData/eXoDOS/*.zip` to discover available extras (Video, Manual, Music). Store in a `game_extras` table. |
| FR-04  | Extract a cover frame from the bundled video via `ffmpeg -ss 10% -i <video>.mp4 -vframes 1 <cover>.jpg`. Cache covers under `~/.cache/exodos-frontend/covers/`. |
| FR-05  | Serve the frontend SPA from the backend in production; Vite dev server with proxy in dev mode (`--watch`). |
| FR-06  | Gallery view: `GET /api/games?page=&limit=&search=&year=&genre=&favorite=&sort=&order=`. |
| FR-07  | Table view: same endpoint, returns the same data. |
| FR-08  | Detail view: `GET /api/games/<id>` returns full game record + extras list. |
| FR-09  | Launch game: `POST /api/games/<id>/launch` spawns `dosbox-pure-unleashed`. Returns process status. |
| FR-10  | User data (favorite, play_count, last_played) stored in `user_data` table. Updated via `PATCH /api/games/<id>` and `POST /api/games/<id>/launch`. |
| FR-11  | Filters combine with AND logic across fields. |
| FR-12  | Backend binds only to `127.0.0.1` (no external network exposure). |
| FR-13  | A single wrapper script (`run.sh`) starts the backend + serves the frontend. `--watch` flag enables Vite dev server + FastAPI reload. |

---

## 7. Non-Functional Requirements

| ID     | Description |
|--------|-------------|
| NFR-01 | Startup time: XML import under 60 seconds for 7,634 games (one-time). Subsequent starts serve from SQLite (under 2 seconds). |
| NFR-02 | API response time: filtered list queries under 200ms for 7,634 records. |
| NFR-03 | Frontend: first meaningful paint under 500ms after page load. |
| NFR-04 | Cover extraction: must not block app startup. Run as a background task; games without covers yet show a placeholder. |
| NFR-05 | All data paths are configurable via environment variables or a config file (data directory, cache directory, DB path). |
| NFR-06 | No external network calls required for core operation (enrichment is optional/deferred). |

---

## 8. Architecture / Technical Approach

```
┌─────────────────────────────────────────────┐
│  Frontend (Browser)                          │
│  Vite + React + TypeScript                   │
│  localhost:5173 (dev) / built static (prod)  │
└──────────────────┬──────────────────────────┘
                   │ HTTP REST
┌──────────────────▼──────────────────────────┐
│  Backend (Python)                            │
│  FastAPI + SQLite                            │
│  localhost:8000                              │
│                                              │
│  ┌──────────┐  ┌─────────┐  ┌────────────┐  │
│  │ XML      │  │ SQLite  │  │ Background │  │
│  │ Import   │──│  DB     │  │ Tasks      │  │
│  │ (first   │  │         │  │ - Cover    │  │
│  │  run)    │  │         │  │   extract  │  │
│  └──────────┘  └─────────┘  └────────────┘  │
│                                              │
│  Subprocess: dosbox-pure-unleashed           │
└──────────────────────────────────────────────┘
```

### 8.1 Backend

- **Framework**: FastAPI (Python 3.12+)
- **Package manager**: `uv` (pip compatible)
- **Database**: SQLite via `sqlite3` stdlib or `aiosqlite`
- **XML parsing**: `xml.etree.ElementTree` (stdlib, iterparse for streaming the 37MB file)
- **Subprocess**: `subprocess.Popen` for launching `dosbox-pure-unleashed`
- **Cover extraction**: `subprocess.run(['ffmpeg', ...])` in a `BackgroundTasks`
- **Image serving**: Static file serving of cover cache directory

### 8.2 Frontend

- **Framework**: React 19 + TypeScript
- **Build**: Vite (no Next.js, no SSR)
- **Styling**: Plain CSS modules or a minimal CSS reset — no component library
- **API client**: `fetch` (no Axios dependency needed)
- **Routing**: React Router for `/gallery`, `/table`, `/game/:id`
- **State**: React context or `useState`/`useRef` — no Redux

### 8.3 Data Flow

1. **Import** (one-time / on XML change):
   - Unzip `XODOSMetadata.zip` → read `xml/all/MS-DOS.xml`
   - Stream-parse XML with `iterparse`
   - INSERT or REPLACE into `games` table
   - Scan `Content/GameData/eXoDOS/` → INSERT into `game_extras`

2. **Query** (runtime):
   - SQLite SELECT with WHERE clauses built from query params
   - JOIN with `user_data` for play_count, favorite, last_played
   - JOIN with `game_extras` for available extras

3. **Launch** (on demand):
   - Lookup game's zip path in `eXo/eXoDOS/<Title>.zip`
   - `subprocess.Popen(['dosbox-pure-unleashed', zip_path])`
   - Log and return

4. **Cover extraction** (background):
   - On first run or when new GameData zips are found
   - For each game with a video: `ffmpeg -ss 10% -i <video> -vframes 1 <cache>/<id>.jpg`
   - Store cover path in DB
   - Games without video: use `missing_cover` placeholder

---

## 9. Data Model / SQLite Schema

### 9.1 `games` — from LaunchBox XML

```sql
CREATE TABLE games (
    id              TEXT PRIMARY KEY,          -- LaunchBox <ID> (UUID)
    database_id     INTEGER,                   -- LaunchBox <DatabaseID> (MobyGames)
    title           TEXT NOT NULL,
    sort_title      TEXT,
    platform        TEXT DEFAULT 'MS-DOS',
    developer       TEXT,
    publisher       TEXT,
    genre           TEXT,
    series          TEXT,
    source          TEXT,                       -- Commercial, Freeware, etc.
    release_date    TEXT,                       -- ISO 8601 from <ReleaseDate>
    release_type    TEXT,
    rating          TEXT,                       -- ESRB rating string
    community_rating REAL,                      -- <CommunityStarRating>
    community_votes INTEGER,                    -- <CommunityStarRatingTotalVotes>
    play_mode       TEXT,                       -- Single Player, Multiplayer, etc.
    max_players     INTEGER,
    description     TEXT,                       -- <Notes>
    video_url       TEXT,                       -- YouTube URL
    wikipedia_url   TEXT,                       -- Wikipedia page
    manual_path     TEXT,                       -- relative path to manual PDF
    application_path TEXT,                      -- original .bat launcher path
    root_folder     TEXT,                       -- game root folder within zip
    status          TEXT,
    clone_of        TEXT,
    region          TEXT,
    version         TEXT,
    is_favorite     INTEGER DEFAULT 0,          -- from XML <Favorite>
    play_count      INTEGER DEFAULT 0,          -- from XML <PlayCount>
    play_time       INTEGER DEFAULT 0,          -- from XML <PlayTime>
    is_broken       INTEGER DEFAULT 0,          -- from XML <Broken>
    is_hidden       INTEGER DEFAULT 0,          -- from XML <Hide>
    is_completed    INTEGER DEFAULT 0,          -- from XML <Completed>
    game_zip_path   TEXT,                       -- computed: eXo/eXoDOS/<Title>.zip
    metadata_import_date TEXT                    -- when this record was imported/updated
);

CREATE INDEX idx_games_title ON games(title);
CREATE INDEX idx_games_genre ON games(genre);
CREATE INDEX idx_games_year ON games(release_date);
CREATE INDEX idx_games_rating ON games(community_rating DESC);
```

### 9.2 `game_extras` — available extras per game

```sql
CREATE TABLE game_extras (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id         TEXT NOT NULL REFERENCES games(id),
    extra_type      TEXT NOT NULL,              -- 'video', 'manual', 'music'
    file_path       TEXT NOT NULL,              -- path inside GameData zip
    zip_path        TEXT NOT NULL,              -- GameData zip path on disk
    file_size       INTEGER
);

CREATE INDEX idx_extras_game ON game_extras(game_id);
CREATE INDEX idx_extras_type ON game_extras(extra_type);
```

### 9.3 `covers` — cover image cache

```sql
CREATE TABLE covers (
    game_id         TEXT PRIMARY KEY REFERENCES games(id),
    source          TEXT NOT NULL,              -- 'video_frame', 'placeholder', 'enriched'
    file_path       TEXT,                       -- path to cached cover image
    extracted_at    TEXT                        -- timestamp
);
```

### 9.4 `schema_version` — migration tracking

```sql
CREATE TABLE schema_version (
    version         INTEGER PRIMARY KEY,
    applied_at      TEXT NOT NULL DEFAULT (datetime('now'))
);
```

---

## 10. API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/games` | List games with pagination & filtering. Query params: `page` (default 1), `limit` (default 50, max 200), `search`, `year`, `genre`, `favorite` (bool), `sort` (title/year/rating), `order` (asc/desc). |
| `GET` | `/api/games/:id` | Full detail for one game, including extras and cover. |
| `PATCH` | `/api/games/:id` | Update mutable fields: `favorite`, `play_count`, `last_played`. |
| `POST` | `/api/games/:id/launch` | Spawn `dosbox-pure-unleashed`. Updates `play_count` and `last_played`. |
| `GET` | `/api/extras/:id/:type` | Redirect or stream the extra file (video/manual/music). |
| `GET` | `/api/genres` | List all distinct genres for filter dropdown. |
| `GET` | `/api/years` | List all distinct years for filter dropdown. |
| `GET` | `/api/stats` | Library stats: total games, genres count, etc. |
| `POST` | `/api/admin/reimport` | Force re-import of XML (triggered manually or via wrapper). |
| `GET` | `/api/admin/status` | Import status, cover extraction progress. |

### 10.1 Response Formats

**List response:**
```json
{
  "games": [...],
  "total": 7634,
  "page": 1,
  "limit": 50,
  "total_pages": 153
}
```

**Game detail:**
```json
{
  "id": "1af39b18-...",
  "title": "Death Rally",
  "developer": "Remedy Entertainment",
  "publisher": "GT Interactive Software Corp.",
  "genre": "Action; Racing & Driving",
  "release_date": "1996-09-06",
  "year": 1996,
  "community_rating": 4.0,
  "community_votes": 12,
  "rating": "Not Rated",
  "play_mode": "Multiplayer",
  "max_players": 4,
  "series": "Death Rally series; Playlist: Remote Multiplayer",
  "description": "Death Rally is a top-down racing game...",
  "video_url": "http://www.youtube.com/watch?v=GDMZvp2APYk",
  "wikipedia_url": null,
  "manual_path": "Manuals/MS-DOS/Death Rally (1996).pdf",
  "is_favorite": true,
  "play_count": 0,
  "last_played": null,
  "cover": {
    "source": "video_frame",
    "url": "/covers/1af39b18-....jpg"
  },
  "extras": [
    {"type": "video", "path": "Videos/MS-DOS/Death Rally (1996).mp4"},
    {"type": "manual", "path": "Manuals/MS-DOS/Death Rally (1996).pdf"},
    {"type": "music", "path": "Music/MS-DOS/Death Rally (1996).S3M"}
  ]
}
```

---

## 11. External Integrations

### 11.1 Dosbox Pure Unleashed

- **Binary**: `/usr/bin/dosbox-pure-unleashed` (Arch AUR package `dosbox-pure-unleashed-bin`)
- **Version**: 1.0 preview 5
- **Invocation**: `dosbox-pure-unleashed "<full_path_to_game.zip>"`
- **Behavior**: Loads the zip, shows the Pure start menu if multiple executables exist, or auto-runs if only one.
- **Exit**: User closes the window; process terminates.
- **Error handling**: Backend captures stderr, returns to frontend on failure.

### 11.2 ffmpeg (Cover Extraction)

- **Invocation**: `ffmpeg -ss <position> -i <video>.mp4 -vframes 1 -q:v 2 <output>.jpg`
- **Position**: 10% into the video duration (captures gameplay, not intro logo).
- **Fallback**: If ffmpeg fails (no video or corrupt), use placeholder image.

### 11.3 LaunchBox Games Database (Deferred)

- **URL**: `https://gamesdb.launchbox-app.com/Metadata.zip` (104MB, updated daily)
- **Purpose**: Enrich cover art and metadata for games that have no local video.
- **Will be evaluated** as a future task: check if the zip contains downloadable
  cover images or just metadata URLs.

---

## 12. Error Handling / Edge Cases

| Scenario | Handling |
|----------|----------|
| Game zip not found on disk | Detail view shows "Game files missing"; launch button disabled. |
| `dosbox-pure-unleashed` not installed | Backend returns 500 with message "Dosbox Pure Unleashed not found at /usr/bin/dosbox-pure-unleashed"; frontend shows toast. |
| Launch fails (process exits immediately with error) | Backend captures exit code + stderr. Frontend shows toast: "Failed to launch <Title>: <stderr summary>". |
| XML import fails (corrupt file) | Show error in `GET /admin/status`; continue serving last-known-good DB. |
| No ffmpeg installed | Skip cover extraction entirely; all games show placeholder. Log a warning. |
| GameData zip not found | No extras listed for that game. |
| Database locked (concurrent write during read) | Use WAL mode for SQLite; retry reads. |
| User tries to access from another machine | Backend binds `127.0.0.1` so external connections are refused. |

---

## 13. Security / Privacy

- No authentication — this is a local-only tool.
- Backend binds to `127.0.0.1` only.
- No external telemetry, analytics, or tracking.
- Subprocess (`dosbox-pure-unleashed`) runs as the current user with standard permissions.
- User data (favorites, play counts) never leaves the local SQLite DB.

---

## 14. Observability / Logging

- Python `logging` module (structured or plain), output to stdout.
- Log levels: INFO for normal operation, WARNING for recoverable issues,
  ERROR for failures.
- Key events logged: XML import start/complete, game launch attempt,
  cover extraction per game, API errors.

---

## 15. Project Structure

```
exodos-frontend/
├── run.sh                     # Wrapper script (start everything, --watch for dev)
├── pyproject.toml             # uv / Python project config
├── README.md
├── docs/
│   └── spec.md                # This file (canonical)
├── backend/
│   ├── main.py                # FastAPI entrypoint
│   ├── config.py              # Configuration (paths, env vars)
│   ├── database.py            # SQLite connection, schema, migrations
│   ├── importer.py            # LaunchBox XML → SQLite parser
│   ├── scanner.py             # GameData zip scanner (extras discovery)
│   ├── covers.py              # Cover extraction (ffmpeg), caching
│   ├── launcher.py            # Subprocess: dosbox-pure-unleashed
│   ├── models.py              # Pydantic models for API
│   ├── routes/
│   │   ├── games.py           # /api/games endpoints
│   │   ├── admin.py           # /api/admin endpoints
│   │   └── extras.py          # /api/extras endpoints
│   ├── tests/
│   │   ├── test_importer.py   # XML parsing tests
│   │   ├── test_database.py   # DB schema and query tests
│   │   ├── test_api.py        # API endpoint tests
│   │   └── test_launcher.py   # Subprocess launch tests (mocked)
│   └── requirements.txt       # or generated by uv
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   └── src/
│       ├── main.tsx           # Entry point
│       ├── App.tsx            # Router setup
│       ├── api.ts             # API client (fetch wrapper)
│       ├── components/
│       │   ├── Gallery.tsx    # Cover grid view
│       │   ├── Table.tsx      # Tabular view
│       │   ├── Detail.tsx     # Game detail view
│       │   ├── FilterBar.tsx  # Search + filters
│       │   ├── CoverImage.tsx # Lazy-loaded cover with placeholder
│       │   └── Toast.tsx      # Toast notification system
│       ├── types.ts           # TypeScript type definitions
│       └── styles/
│           └── main.css       # Global styles
└── .gitignore
```

---

## 16. Wrapper Script (`run.sh`)

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

if [ "${1:-}" = "--watch" ]; then
    # Dev mode: Vite HMR + FastAPI with reload
    echo "[dev] Starting backend (uvicorn --reload)..."
    cd "$SCRIPT_DIR/backend" && uvicorn main:app --host 127.0.0.1 --port 8000 --reload &
    BACKEND_PID=$!
    echo "[dev] Starting frontend (Vite dev server)..."
    cd "$SCRIPT_DIR/frontend" && npm run dev &
    FRONTEND_PID=$!
    trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
    echo "[dev] Backend: http://127.0.0.1:8000 | Frontend: http://127.0.0.1:5173"
    wait
else
    # Production: build frontend, serve by FastAPI
    echo "[prod] Building frontend..."
    cd "$SCRIPT_DIR/frontend" && npm run build
    echo "[prod] Starting backend..."
    cd "$SCRIPT_DIR/backend" && uvicorn main:app --host 127.0.0.1 --port 8000
fi
```

---

## 17. Testing Plan

### 17.1 Backend (`pytest`)

1. **XML importer tests** — Parse a small valid LaunchBox XML snippet, verify
   records are inserted into SQLite with correct field mapping.
2. **XML importer edge cases** — Empty `<Game>` entries, missing optional
   fields, malformed dates, special characters in titles.
3. **Database schema tests** — Verify CREATE TABLE statements run, indexes exist,
   WAL mode is enabled.
4. **API endpoint tests** — Use FastAPI `TestClient` to verify `/api/games`
   returns correct pagination, filtering, sorting.
5. **Launcher tests** — Mock `subprocess.Popen`, verify correct args are passed.
6. **Cover extraction tests** — Mock `subprocess.run` for `ffmpeg`, verify
   the correct command is built.

### 17.2 Frontend (Manual Smoke)

1. Start the app, confirm gallery loads with covers where available.
2. Apply a text filter, confirm results narrow.
3. Switch to table view, sort by year descending.
4. Click a game, confirm detail page shows all fields.
5. Favorite/unfavorite a game, confirm the toggle persists across refreshes.
6. Launch a game, confirm Dosbox Pure starts.
7. Force a launch failure (rename a zip), confirm toast notification appears.
8. Restart the app, confirm favorites and play counts are preserved.

---

## 18. Stretch Goals (v2+)

- Online cover art enrichment from LaunchBox Games Database `Metadata.zip`.
- Bulk cover extraction progress bar in the frontend.
- Playlists / collections (e.g., "3dfx Games", "MT-32 Games").
- Keyboard shortcuts for navigation (arrow keys in gallery, Enter to launch).
- Custom Dosbox Pure config overrides per game.
- Mark games as completed/hidden/broken.
- Dark mode / customizable theme.

---

## 19. Deferred-but-Promising Ideas (`keep`)

- **LaunchBox Metadata.zip** for cover art enrichment — 104MB free download,
  updated daily. Worth evaluating whether it contains downloadable image URLs
  or embedded images.
- **IGDB / Twitch API** — free for non-commercial use, more comprehensive
  game metadata and art. Needs title-based matching.
- **TheGamesDB.net** — open REST API with box art, simpler than IGDB.
- **ScreenScraper.fr** — Community-driven, Creative Commons, popular in
  retro emulation circles.
- **Full eXoDOS torrent** — The official FAQ states cover art is included
  in the full distribution. The user may be able to download just the
  `Images/` folder from the official torrent.

---

## 20. Open Questions / Assumptions

- **Assumption**: `dosbox-pure-unleashed` accepts a ZIP path as its first
  positional argument. Confirmed via source code analysis of `OnLoad()` in
  `main.cpp` — the first non-flag argument is used as `game.path`.
- **Assumption**: GameData zips exist for only a subset of games (6,151 zips
  for 7,634 games). Games without GameData zips will have no extras and
  placeholders for covers until enrichment is added.
- **Assumption**: `XODOSMetadata.zip` won't change frequently. Re-import
  logic compares file modification time against `metadata_import_date` in DB.
- **Open**: Exact layout of the LaunchBox `Metadata.zip` contents. To be
  evaluated when enrichment is implemented.
- **Open**: Whether `dosbox-pure-unleashed` auto-runs certain zips or always
  shows the start menu. Current understanding: it shows the menu unless
  there's only one executable.
