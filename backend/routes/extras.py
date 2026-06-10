"""API routes for streaming extras (video, manual, music)."""

import logging
import sqlite3
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse

from .. import database

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

MIME_TYPES = {
    "video": "video/mp4",
    "manual": "application/pdf",
    "music": "application/octet-stream",
}

CONTENT_DISPOSITION = {
    "video": "inline",
    "manual": "inline",
    "music": "attachment",
}


def get_db() -> sqlite3.Connection:
    """Dependency: return the current database connection."""
    conn = database.get_connection()
    if conn is None:
        raise HTTPException(status_code=503, detail="Database not initialized")
    return conn


def _stream_from_zip(zip_path: str, member_path: str, mime: str, disposition: str):
    """Generator that yields chunks from a file inside a zip archive."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        with zf.open(member_path) as f:
            while chunk := f.read(65536):  # 64 KB chunks
                yield chunk


def _stream_from_zip_range(
    zip_path: str, member_path: str, mime: str, range_header: str
):
    """Generator that handles partial content (Range requests)."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        info = zf.getinfo(member_path)
        total_size = info.file_size

        # Parse Range: bytes=START-END
        range_val = range_header.replace("bytes=", "").strip()
        parts = range_val.split("-")
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if len(parts) > 1 and parts[1] else total_size - 1
        end = min(end, total_size - 1)
        chunk_size = end - start + 1

        with zf.open(member_path) as f:
            f.seek(start)
            remaining = chunk_size
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                yield chunk
                remaining -= len(chunk)


@router.get("/extras/{game_id}/{extra_type}")
def stream_extra(
    game_id: str,
    extra_type: str,
    request: Request,
    db: sqlite3.Connection = Depends(get_db),
):
    """Stream an extra file (video, manual, or music) from a GameData zip."""
    if extra_type not in ("video", "manual", "music"):
        raise HTTPException(status_code=400, detail=f"Unknown extra type: {extra_type}")

    row = db.execute(
        "SELECT file_path, zip_path FROM game_extras WHERE game_id = ? AND extra_type = ? LIMIT 1",
        (game_id, extra_type),
    ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"No {extra_type} found for this game",
        )

    zip_path = row["zip_path"]
    member_path = row["file_path"]
    mime = MIME_TYPES.get(extra_type, "application/octet-stream")
    disposition = CONTENT_DISPOSITION.get(extra_type, "attachment")

    if not Path(zip_path).is_file():
        raise HTTPException(
            status_code=404, detail=f"GameData zip not found: {zip_path}"
        )

    headers = {"Content-Disposition": f"{disposition}; filename={Path(member_path).name}"}

    range_header = request.headers.get("range")
    if range_header and extra_type == "video":
        # Return 206 Partial Content for video seeking
        with zipfile.ZipFile(zip_path, "r") as zf:
            total = zf.getinfo(member_path).file_size

        parts = range_header.replace("bytes=", "").strip().split("-")
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if len(parts) > 1 and parts[1] else total - 1
        end = min(end, total - 1)

        headers["Content-Range"] = f"bytes {start}-{end}/{total}"
        headers["Content-Length"] = str(end - start + 1)

        return StreamingResponse(
            _stream_from_zip_range(zip_path, member_path, mime, range_header),
            status_code=206,
            media_type=mime,
            headers=headers,
        )

    return StreamingResponse(
        _stream_from_zip(zip_path, member_path, mime, disposition),
        media_type=mime,
        headers=headers,
    )
