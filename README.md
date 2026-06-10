# eXoDOS Frontend

Web-based Linux frontend for browsing the [eXoDOS](https://www.retro-exo.com/) library and launching games via [Dosbox Pure Unleashed](https://github.com/schellingb/dosbox-pure-unleashed).

## Dependencies

- **Python** 3.12+
- **[uv](https://docs.astral.sh/uv/)** — Python package manager
- **Node** 20+, npm
- **ffmpeg** — cover frame extraction from game videos
- **[dosbox-pure-unleashed](https://aur.archlinux.org/packages/dosbox-pure-unleashed-bin)** — game launcher (Arch AUR)

## Setup

```bash
# Clone
git clone <repo-url> && cd exodos-frontend

# Backend
cd backend && uv sync && cd ..

# Frontend
cd frontend && npm install && cd ..
```

## Data directory

Set `EXODOS_DATA_DIR` to your eXoDOS root. The expected layout:

```
EXODOS_DATA_DIR/
├── Content/
│   ├── XODOSMetadata.zip      # LaunchBox XML (37 MB, 7,634 games)
│   └── GameData/eXoDOS/       # Per-game zips with videos/manuals/music
└── eXo/eXoDOS/                # Game zips
```

## Running

```bash
# Production (builds frontend, serves from FastAPI)
./run.sh

# Development (Vite HMR + FastAPI --reload)
./run.sh --watch
```

| Mode | Backend | Frontend |
|---|---|---|
| Production | `http://127.0.0.1:8000` | Served by backend |
| Dev | `http://127.0.0.1:8000` | `http://127.0.0.1:5173` |

## First run

On first start, the backend:

1. Reads `XODOSMetadata.zip` and imports 7,634 games into SQLite (~4 seconds)
2. Scans `Content/GameData/eXoDOS/` for video/manual/music extras (background)
3. Extracts cover frames from game videos via ffmpeg (background)

The API and frontend are available immediately — covers and extras populate progressively.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `EXODOS_DATA_DIR` | `~/eXoDOS/` | eXoDOS root directory |
| `EXODOS_CACHE_DIR` | `~/.cache/exodos-frontend/` | Cache (DB, covers) |
| `EXODOS_DB_PATH` | `$CACHE_DIR/exodos.db` | SQLite database path |
| `EXODOS_HOST` | `127.0.0.1` | Bind address |
| `EXODOS_PORT` | `8000` | Bind port |

## Development

- Backend: `backend/` — FastAPI (Python), auto-reloads on change
- Frontend: `frontend/` — Vite + React + TypeScript, HMR via proxy
- Vite proxies `/api/*` and `/covers/*` to the backend
- API docs: `http://127.0.0.1:8000/docs` (OpenAPI)

## Testing

```bash
# Backend tests (58 tests)
cd backend && uv run pytest

# Frontend — manual smoke test:
# 1. Open the gallery, confirm covers load
# 2. Apply a text filter, confirm results narrow
# 3. Switch to table view, sort by year
# 4. Click a game, check detail page
# 5. Favorite/unfavorite, confirm persistence
# 6. Launch a game, confirm Dosbox Pure starts
# 7. Trigger a launch error, confirm toast appears
```

## Architecture

```
┌─────────────────────────────┐
│  React + TypeScript (Vite)  │  localhost:5173 (dev)
└──────────────┬──────────────┘
               │ REST /api
┌──────────────▼──────────────┐
│  FastAPI (Python) + SQLite  │  localhost:8000
│                              │
│  Import → DB → API           │
│  Scanner → extras            │
│  Covers → ffmpeg frames      │
│  Launch → dosbox-pure        │
└──────────────────────────────┘
```
