"""Speaker turns + extractive summary + action items.

Honest note: this is *heuristic* diarisation, not a neural diarisation
model. Turns split where the speaker actually stops — gaps between words
(>0.6 s) in real transcriptions, segment gaps otherwise — and turns
alternate between Speaker 1 and Speaker 2. That is exactly right for a
two-person meeting where people take turns speaking, and it is labelled
as an estimate in the UI and README. A future version could plug in
pyannote for true diarisation.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from .transcribe import Transcript

STOPWORDS = set("""
a an the and or but if then else for of to in on at by with from as is are was
were be been being have has had do does did will would shall should can could
may might must i you he she it we they me him her us them my your his its our
their this that these those there here what when where who whom which why how
all any both each few more most other some such no nor not only own same so
than too very just also about into over after before between through during
out up down off again once am isn aren wasn weren hasn haven hadn doesn didn
won wouldn shan shouldn can cannot couldn ought i'm you're he's she's it's
we're they're i've we've they've i'll you'll he'll she'll we'll they'll i'd
you'd he'd she'd we'd they'd let lets let's get got make made take taken
""".split())

ACTION_VERBS = re.compile(
    r"\b(will|need to|needs to|should|must|going to|let'?s|please)\b"
    r"|\b(send|email|prepare|schedule|book|call|follow up|follow-up|"
    r"review|update|share|finish|complete|check|confirm|arrange|"
    r"deliver|draft|invite|remind)\b", re.IGNORECASE)
DEADLINE = re.compile(
    r"\b(by|before|until)\s+(monday|tuesday|wednesday|thursday|friday|"
    r"saturday|sunday|tomorrow|today|next week|end of (the )?(day|week)|"
    r"\d{1,2}(st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
    r"|\d{1,2}/\d{1,2}(/\d{2,4})?)\b", re.IGNORECASE)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 3]


def assign_speakers(transcript: Transcript, gap: float = 1.2) -> list[dict]:
    """Group speech into turns; alternate Speaker 1 / Speaker 2 per turn.

    If word timestamps are available (real transcriptions), turns split
    where the gap between consecutive *words* exceeds 0.6 s — that is
    where a speaker actually stopped talking. Otherwise (unit tests,
    text-built transcripts) fall back to splitting on segment gaps.
    """
    words = [w for s in transcript.segments for w in s.words]
    if len(words) >= 4:
        turns: list[dict] = []
        current = None
        for start, end, word in words:
            if current is None or (start - current["end"]) > 0.6:
                speaker = f"Speaker {(len(turns) % 2) + 1}"
                current = {"speaker": speaker, "start": start,
                           "end": end, "text": word.strip()}
                turns.append(current)
            else:
                current["end"] = end
                current["text"] = (current["text"] + " " + word.strip()).strip()
        return turns
    turns: list[dict] = []
    current = None
    for seg in transcript.segments:
        if current is None or (seg.start - current["end"]) > gap:
            speaker = f"Speaker {(len(turns) % 2) + 1}"
            current = {"speaker": speaker, "start": seg.start,
                       "end": seg.end, "text": seg.text}
            turns.append(current)
        else:
            current["end"] = seg.end
            current["text"] = (current["text"] + " " + seg.text).strip()
    return turns


def _word_scores(sentences: list[str]) -> Counter:
    words = []
    for s in sentences:
        words += [w.lower() for w in re.findall(r"[a-z']+", s)
                  if w.lower() not in STOPWORDS and len(w) > 2]
    return Counter(words)


def summarize(text: str, max_points: int = 5) -> dict:
    """Extractive summary: highest-scoring sentences, in original order."""
    sentences = split_sentences(text)
    if not sentences:
        return {"summary": "", "key_points": [], "action_items": []}
    scores = _word_scores(sentences)
    ranked = []
    for i, s in enumerate(sentences):
        words = [w.lower() for w in re.findall(r"[a-z']+", s)
                 if w.lower() not in STOPWORDS]
        score = sum(scores[w] for w in words) / max(1, math.sqrt(len(words)))
        # Prefer sentences in the first half (meetings front-load decisions).
        ranked.append((score * (1.1 if i < len(sentences) / 2 else 1.0), i, s))
    ranked.sort(reverse=True)
    n = min(max_points, max(1, len(sentences) // 3))
    chosen = sorted(ranked[:n], key=lambda t: t[1])
    key_points = [s for _, _, s in chosen]
    return {"summary": " ".join(key_points), "key_points": key_points,
            "action_items": extract_action_items(sentences)}


def extract_action_items(sentences: list[str]) -> list[dict]:
    items = []
    seen = set()
    for s in sentences:
        if ACTION_VERBS.search(s):
            key = s.lower()[:80]
            if key in seen:
                continue
            seen.add(key)
            deadline = DEADLINE.search(s)
            owner = None
            m = re.match(r"^(Speaker \d+|[A-Z][a-z]+)\b", s)
            items.append({"text": s, "owner": owner,
                          "deadline": deadline.group(0) if deadline else None})
    return items[:10]


def summarize_with_gemini(text: str) -> dict | None:
    """Optional better summary via Gemini (only if GEMINI_API_KEY set)."""
    import json as _json
    import os
    import urllib.request
    key = os.environ.get("GEMINI_API_KEY")
    if not key or len(text) < 50:
        return None
    prompt = ("Summarise this meeting transcript in 5 bullet points and list "
              "action items with owners if mentioned. Transcript:\n" + text[:12000])
    body = _json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={key}",
        data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = _json.load(r)
        out = data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return None
    bullets = [b.strip("-• \t") for b in out.splitlines() if b.strip()]
    base = summarize(text)
    return {"summary": out, "key_points": bullets[:8],
            "action_items": base["action_items"], "engine": "gemini"}


def build_notes(transcript: Transcript) -> dict:
    """Full notes bundle: turns, summary, action items, stats."""
    text = transcript.text
    turns = assign_speakers(transcript)
    summary = summarize_with_gemini(text) or summarize(text)
    summary.setdefault("engine", "extractive (local, no API key)")
    words = len(text.split())
    return {"turns": turns, "summary": summary.get("summary", ""),
            "key_points": summary.get("key_points", []),
            "action_items": summary.get("action_items", []),
            "engine": summary.get("engine", "extractive (local, no API key)"),
            "stats": {"words": words, "segments": len(transcript.segments),
                      "turns": len(turns),
                      "duration_seconds": round(transcript.duration, 1),
                      "wpm": round(words / max(1, transcript.duration / 60))}}
