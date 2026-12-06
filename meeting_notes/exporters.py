"""Exporters: TXT / SRT / VTT transcripts, Markdown + PDF summaries."""

from __future__ import annotations

import io

from .transcribe import Transcript


def _ts(seconds: float, sep: str = ".") -> str:
    seconds = max(0.0, float(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", sep)


def to_txt(transcript: Transcript, turns: list[dict] | None = None) -> str:
    if turns:
        lines = []
        for t in turns:
            lines.append(f"[{_ts(t['start'])}] {t['speaker']}: {t['text']}")
        return "\n\n".join(lines) + "\n"
    return "\n".join(
        f"[{_ts(s.start)}] {s.text}" for s in transcript.segments) + "\n"


def to_srt(transcript: Transcript) -> str:
    out = []
    for i, s in enumerate(transcript.segments, 1):
        out.append(f"{i}\n{_ts(s.start, ',')} --> {_ts(s.end, ',')}\n{s.text}\n")
    return "\n".join(out)


def to_vtt(transcript: Transcript) -> str:
    out = ["WEBVTT\n"]
    for s in transcript.segments:
        out.append(f"{_ts(s.start)} --> {_ts(s.end)}\n{s.text}\n")
    return "\n".join(out)


def summary_markdown(title: str, notes: dict, transcript: Transcript) -> str:
    lines = [f"# {title}", "",
             f"_Duration: {transcript.duration:.0f}s · "
             f"{notes['stats']['words']} words · "
             f"Language: {transcript.language}_", "",
             "## Summary", "", notes["summary"] or "_No summary._", "",
             "## Key points", ""]
    for p in notes["key_points"]:
        lines.append(f"- {p}")
    lines += ["", "## Action items", ""]
    if notes["action_items"]:
        for a in notes["action_items"]:
            dl = f" (by {a['deadline']})" if a.get("deadline") else ""
            lines.append(f"- [ ] {a['text']}{dl}")
    else:
        lines.append("- _None detected._")
    lines += ["", "## Transcript", ""]
    for t in notes["turns"]:
        lines.append(f"**[{_ts(t['start'])}] {t['speaker']}:** {t['text']}")
        lines.append("")
    return "\n".join(lines)


def summary_pdf(title: str, notes: dict, transcript: Transcript) -> bytes:
    """Summary PDF via reportlab (no external service)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=title)
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]),
             Paragraph(f"Duration {transcript.duration:.0f}s · "
                       f"{notes['stats']['words']} words · "
                       f"Language {transcript.language}", styles["Normal"]),
             Spacer(1, 12)]
    for heading, items in (("Summary", [notes["summary"]]),
                           ("Key points", notes["key_points"]),
                           ("Action items",
                            [a["text"] for a in notes["action_items"]])):
        story.append(Paragraph(heading, styles["Heading2"]))
        for item in items:
            if item:
                story.append(Paragraph(item, styles["Normal"]))
        story.append(Spacer(1, 8))
    story.append(Paragraph("Transcript", styles["Heading2"]))
    for t in notes["turns"]:
        story.append(Paragraph(
            f"[{_ts(t['start'])}] {t['speaker']}: {t['text']}",
            styles["Normal"]))
    doc.build(story)
    return buf.getvalue()
