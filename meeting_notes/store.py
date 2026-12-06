"""SQLite storage (stdlib only) for meetings + transcripts + notes."""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS meetings (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source_filename TEXT,
    created_at REAL NOT NULL,
    language TEXT,
    duration REAL,
    transcript_json TEXT NOT NULL,
    notes_json TEXT NOT NULL
);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def save_meeting(conn, title: str, transcript: dict, notes: dict,
                 source_filename: str = "") -> str:
    mid = uuid.uuid4().hex[:12]
    conn.execute(
        "INSERT INTO meetings VALUES (?,?,?,?,?,?,?,?)",
        (mid, title, source_filename, time.time(),
         transcript.get("language", "en"), transcript.get("duration", 0.0),
         json.dumps(transcript), json.dumps(notes)))
    conn.commit()
    return mid


def get_meeting(conn, mid: str) -> dict | None:
    row = conn.execute("SELECT * FROM meetings WHERE id=?", (mid,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["transcript"] = json.loads(d.pop("transcript_json"))
    d["notes"] = json.loads(d.pop("notes_json"))
    return d


def list_meetings(conn) -> list[dict]:
    rows = conn.execute(
        "SELECT id, title, source_filename, created_at, language, duration, "
        "transcript_json FROM meetings ORDER BY created_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        t = json.loads(d.pop("transcript_json"))
        d["words"] = len(" ".join(s["text"] for s in t["segments"]).split())
        d["preview"] = " ".join(s["text"] for s in t["segments"])[:160]
        out.append(d)
    return out


def search_meetings(conn, query: str) -> list[dict]:
    q = query.lower()
    return [m for m in list_meetings(conn)
            if q in m["title"].lower() or q in m["preview"].lower()]


def delete_meeting(conn, mid: str) -> bool:
    cur = conn.execute("DELETE FROM meetings WHERE id=?", (mid,))
    conn.commit()
    return cur.rowcount > 0
