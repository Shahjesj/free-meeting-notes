"""Local transcription with faster-whisper.

The Whisper model runs entirely on this machine (CPU). The default model
is ``tiny`` (~75 MB, downloaded once) — fast and good enough for clear
meeting audio. ``base``/``small`` are more accurate and can be selected
with ``--model`` / the ``MEETING_NOTES_MODEL`` env var.

Audio/video of any format ffmpeg understands is decoded to 16 kHz mono
WAV first, because that is what Whisper expects.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MODEL = os.environ.get("MEETING_NOTES_MODEL", "tiny")

_MODEL = None
_MODEL_NAME = None


@dataclass
class Segment:
    start: float
    end: float
    text: str
    words: list = field(default_factory=list)  # [(start, end, word)]

    def to_dict(self) -> dict:
        return {"start": round(self.start, 2), "end": round(self.end, 2),
                "text": self.text.strip()}


@dataclass
class Transcript:
    segments: list = field(default_factory=list)
    language: str = "en"
    duration: float = 0.0

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.segments).strip()

    def to_dict(self) -> dict:
        return {"language": self.language, "duration": round(self.duration, 2),
                "segments": [s.to_dict() for s in self.segments]}

    @classmethod
    def from_dict(cls, data: dict) -> "Transcript":
        segs = [Segment(s["start"], s["end"], s["text"])
                for s in data.get("segments", [])]
        return cls(segments=segs, language=data.get("language", "en"),
                   duration=data.get("duration", 0.0))


def decode_to_wav(src: str | Path, out: str | Path) -> Path:
    """Decode any audio/video file to 16 kHz mono WAV via ffmpeg."""
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src),
           "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not Path(out).exists():
        raise RuntimeError(f"ffmpeg could not decode {src}: "
                           f"{result.stderr.strip()[:300]}")
    return Path(out)


def wav_duration(path: str | Path) -> float:
    """Duration of a WAV file in seconds (stdlib only)."""
    import wave
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def _load_model(model_name: str):
    global _MODEL, _MODEL_NAME
    if _MODEL is None or _MODEL_NAME != model_name:
        from faster_whisper import WhisperModel
        # faster-whisper 1.2.1 passes an argument newer PyAV removed;
        # decoding with ffmpeg first (above) avoids that code path.
        _MODEL = WhisperModel(model_name, device="cpu", compute_type="int8")
        _MODEL_NAME = model_name
    return _MODEL


def transcribe(path: str | Path, model_name: str = DEFAULT_MODEL,
               language: str | None = None) -> Transcript:
    """Transcribe an audio/video file. Returns segments + language."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "audio.wav"
        decode_to_wav(path, wav)
        duration = wav_duration(wav)
        # faster-whisper 1.2.1's decode_audio passes an argument newer
        # PyAV removed (metadata_errors), so decode with ffmpeg first
        # and hand Whisper a NumPy array instead of a file path.
        import soundfile as sf
        samples, _sr = sf.read(str(wav), dtype="float32")
        model = _load_model(model_name)
        segments, info = model.transcribe(
            samples, language=language, vad_filter=True, word_timestamps=True,
            vad_parameters={"min_silence_duration_ms": 500},
        )
        out = []
        for s in segments:
            if not s.text.strip():
                continue
            words = [(float(w.start), float(w.end), w.word)
                     for w in (s.words or [])]
            out.append(Segment(float(s.start), float(s.end),
                               s.text.strip(), words))
    return Transcript(segments=out, language=info.language or "en",
                      duration=duration)


def transcribe_text_for_tests(text: str) -> Transcript:
    """Build a Transcript from plain text (used by tests / CLI demos)."""
    words = text.split()
    segs, chunk, start = [], [], 0.0
    for i, w in enumerate(words):
        chunk.append(w)
        if len(chunk) >= 12 or i == len(words) - 1:
            segs.append(Segment(start, start + len(chunk) * 0.4, " ".join(chunk)))
            start += len(chunk) * 0.4 + 0.3
            chunk = []
    return Transcript(segments=segs, language="en", duration=start)
