"""CLI: transcribe a meeting file, print/save transcript + summary."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .exporters import summary_markdown, to_srt, to_txt, to_vtt
from .summarize import build_notes
from .transcribe import transcribe


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="meeting-notes",
                                description="Free local meeting notes")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("transcribe", help="Transcribe audio/video to notes")
    t.add_argument("file", help="audio or video file")
    t.add_argument("--model", default="tiny", help="Whisper model (tiny/base/small)")
    t.add_argument("--out", help="output directory (default: <file>-notes)")
    t.add_argument("--language", default=None, help="force language, e.g. en")

    args = p.parse_args(argv)
    if args.cmd == "transcribe":
        src = Path(args.file)
        if not src.exists():
            print(f"File not found: {src}", file=sys.stderr)
            return 2
        print(f"Transcribing {src} ...", file=sys.stderr)
        transcript = transcribe(src, model_name=args.model,
                                language=args.language)
        notes = build_notes(transcript)
        out = Path(args.out) if args.out else src.with_suffix("").with_name(
            src.stem + "-notes")
        out.mkdir(parents=True, exist_ok=True)
        (out / "transcript.txt").write_text(to_txt(transcript, notes["turns"]))
        (out / "transcript.srt").write_text(to_srt(transcript))
        (out / "transcript.vtt").write_text(to_vtt(transcript))
        (out / "notes.md").write_text(
            summary_markdown(src.stem, notes, transcript))
        (out / "notes.json").write_text(json.dumps(
            {"transcript": transcript.to_dict(), "notes": notes}, indent=2))
        print(f"Language: {transcript.language}  "
              f"Duration: {transcript.duration:.1f}s  "
              f"Words: {notes['stats']['words']}")
        print(f"\nSummary: {notes['summary']}\n")
        print("Action items:")
        for a in notes["action_items"]:
            print(f"  - {a['text']}")
        print(f"\nSaved to {out}")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
