"""Tests for Free Meeting Notes — no model download needed for most."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from meeting_notes.exporters import (summary_markdown, summary_pdf, to_srt,
                                     to_txt, to_vtt)
from meeting_notes.store import (connect, delete_meeting, get_meeting,
                                 list_meetings, save_meeting, search_meetings)
from meeting_notes.summarize import (assign_speakers, build_notes,
                                     extract_action_items, split_sentences,
                                     summarize)
from meeting_notes.transcribe import Transcript, Segment, transcribe_text_for_tests

MEETING_TEXT = (
    "Welcome everyone. Today we will finalise the launch plan for the new "
    "website. The launch date is next Friday and the marketing team will "
    "prepare the announcement post. Sarah will send the final prices to the "
    "team by Wednesday. We need to review the homepage design before we go "
    "live. John will update the pricing page and fix the checkout bug. "
    "The budget for ads is five thousand rupees for the first month. "
    "We will meet again on Monday to check progress."
)


def _transcript():
    return transcribe_text_for_tests(MEETING_TEXT)


def test_split_sentences():
    assert len(split_sentences(MEETING_TEXT)) >= 6


def test_summarize_picks_key_points():
    out = summarize(MEETING_TEXT)
    assert out["key_points"]
    assert len(out["key_points"]) <= 5
    assert "launch" in out["summary"].lower()


def test_action_items_found():
    items = extract_action_items(split_sentences(MEETING_TEXT))
    texts = " ".join(i["text"] for i in items).lower()
    assert "sarah" in texts or "send" in texts
    assert "john" in texts or "update" in texts
    assert any(i["deadline"] for i in items)  # "by Wednesday"


def test_speakers_alternate_on_gaps():
    t = Transcript(segments=[
        Segment(0, 2, "Hello."), Segment(4.5, 6, "Hi there."),
        Segment(10, 12, "Back to the plan."),
    ])
    turns = assign_speakers(t)
    assert [x["speaker"] for x in turns] == ["Speaker 1", "Speaker 2", "Speaker 1"]
    assert turns[0]["text"] == "Hello."
    assert turns[1]["text"] == "Hi there."


def test_speakers_split_on_word_gaps():
    t = Transcript(segments=[Segment(
        0, 10, "Hello there. Hi back. Hello again.",
        words=[(0.0, 0.4, "Hello"), (0.5, 0.9, "there."),
               (2.0, 2.3, "Hi"), (2.4, 2.8, "back."),
               (4.0, 4.4, "Hello"), (4.5, 4.9, "again.")])])
    turns = assign_speakers(t)
    assert [x["speaker"] for x in turns] == ["Speaker 1", "Speaker 2", "Speaker 1"]
    assert turns[1]["text"] == "Hi back."


def test_build_notes_stats():
    notes = build_notes(_transcript())
    assert notes["stats"]["words"] == len(MEETING_TEXT.split())
    assert notes["stats"]["turns"] >= 1
    assert notes["key_points"] and notes["action_items"]
    assert "extractive" in notes["engine"]


def test_txt_export_has_timestamps_and_speakers():
    notes = build_notes(_transcript())
    txt = to_txt(_transcript(), notes["turns"])
    assert "Speaker 1:" in txt and "00:00:" in txt


def test_srt_format():
    srt = to_srt(_transcript())
    assert " --> " in srt and "," in srt.splitlines()[1]
    assert srt.startswith("1\n00:00:00,000")


def test_vtt_format():
    vtt = to_vtt(_transcript())
    assert vtt.startswith("WEBVTT")
    assert " --> " in vtt


def test_markdown_summary():
    t = _transcript()
    notes = build_notes(t)
    md = summary_markdown("Launch meeting", notes, t)
    assert "# Launch meeting" in md
    assert "## Action items" in md and "## Transcript" in md


def test_pdf_summary_is_valid_pdf():
    t = _transcript()
    pdf = summary_pdf("Launch meeting", build_notes(t), t)
    assert pdf[:5] == b"%PDF-"
    assert len(pdf) > 500


def test_store_save_get_list_search_delete(tmp_path):
    conn = connect(tmp_path / "test.db")
    t = _transcript()
    mid = save_meeting(conn, "Launch meeting", t.to_dict(), build_notes(t),
                       "meeting.wav")
    got = get_meeting(conn, mid)
    assert got["title"] == "Launch meeting"
    assert got["notes"]["key_points"]
    assert len(list_meetings(conn)) == 1
    assert search_meetings(conn, "launch")
    assert not search_meetings(conn, "zzz-no-match")
    assert delete_meeting(conn, mid) is True
    assert get_meeting(conn, mid) is None


def test_api_health_and_404s():
    from fastapi.testclient import TestClient
    from meeting_notes.app import app
    with TestClient(app) as client:
        assert client.get("/api/health").json()["status"] == "ok"
        assert client.get("/api/meetings/doesnotexist").status_code == 404
        assert client.get("/api/meetings/doesnotexist/export?fmt=txt").status_code == 404
