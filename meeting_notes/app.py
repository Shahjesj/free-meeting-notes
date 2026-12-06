"""FastAPI web app: upload a meeting, get transcript + summary + actions.

Run:  python -m meeting_notes        (or ./run.sh)
Then open http://127.0.0.1:8000
"""

from __future__ import annotations

import shutil
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .exporters import (summary_markdown, summary_pdf, to_srt, to_txt,
                        to_vtt)
from .store import (connect, delete_meeting, get_meeting, list_meetings,
                    save_meeting, search_meetings)
from .summarize import build_notes
from .transcribe import Transcript, transcribe

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DB_PATH = DATA / "meetings.db"
UPLOADS = DATA / "uploads"

app = FastAPI(title="Free Meeting Notes",
              description="Free, local meeting transcription, summaries and "
                          "action items — no account, no subscription.",
              version=__version__)


def _conn():
    return connect(DB_PATH)


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.post("/api/meetings")
async def upload_meeting(file: UploadFile = File(...),
                         title: str | None = Form(None),
                         model: str = Form("tiny")):
    suffix = Path(file.filename or "audio").suffix.lower() or ".wav"
    if suffix not in {".mp3", ".wav", ".m4a", ".mp4", ".ogg", ".flac",
                      ".webm", ".mov", ".mkv", ".aac", ".wma"}:
        raise HTTPException(400, f"Unsupported file type: {suffix}")
    UPLOADS.mkdir(parents=True, exist_ok=True)
    dest = UPLOADS / f"{file.filename}"
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    try:
        transcript = transcribe(dest, model_name=model)
    except Exception as exc:  # noqa: BLE001 — surface as a clean API error
        raise HTTPException(500, f"Transcription failed: {exc}") from exc
    notes = build_notes(transcript)
    mid = save_meeting(_conn(), title or Path(file.filename).stem,
                       transcript.to_dict(), notes, file.filename)
    return {"id": mid, "title": title or Path(file.filename).stem,
            "language": transcript.language, "duration": transcript.duration,
            "notes": notes}


@app.get("/api/meetings")
def list_all(q: str | None = None):
    conn = _conn()
    meetings = search_meetings(conn, q) if q else list_meetings(conn)
    return {"meetings": meetings}


@app.get("/api/meetings/{mid}")
def get_one(mid: str):
    m = get_meeting(_conn(), mid)
    if m is None:
        raise HTTPException(404, "Meeting not found")
    return m


@app.delete("/api/meetings/{mid}")
def delete_one(mid: str):
    if not delete_meeting(_conn(), mid):
        raise HTTPException(404, "Meeting not found")
    return {"deleted": mid}


@app.get("/api/meetings/{mid}/export")
def export(mid: str, fmt: str = "txt"):
    m = get_meeting(_conn(), mid)
    if m is None:
        raise HTTPException(404, "Meeting not found")
    transcript = Transcript.from_dict(m["transcript"])
    notes = m["notes"]
    fmt = fmt.lower()
    if fmt == "txt":
        return Response(to_txt(transcript, notes["turns"]),
                        media_type="text/plain",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{mid}.txt"'})
    if fmt == "srt":
        return Response(to_srt(transcript), media_type="text/plain",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{mid}.srt"'})
    if fmt == "vtt":
        return Response(to_vtt(transcript), media_type="text/vtt",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{mid}.vtt"'})
    if fmt == "md":
        return Response(summary_markdown(m["title"], notes, transcript),
                        media_type="text/markdown",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{mid}-notes.md"'})
    if fmt == "pdf":
        return Response(summary_pdf(m["title"], notes, transcript),
                        media_type="application/pdf",
                        headers={"Content-Disposition":
                                 f'attachment; filename="{mid}-notes.pdf"'})
    raise HTTPException(400, "fmt must be txt, srt, vtt, md or pdf")


app.mount("/", StaticFiles(directory=BASE / "static", html=True),
          name="static")


def main() -> None:
    import uvicorn
    uvicorn.run("meeting_notes.app:app", host="127.0.0.1", port=8000)
