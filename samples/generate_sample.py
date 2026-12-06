"""Generate samples/sample-meeting.wav with Kokoro (two voices, turns).

Run: .venv/bin/python samples/generate_sample.py
Requires the Kokoro model already downloaded by ClingoVoice
(~/workspace/job-projects/clingovoice-desktop/models/).
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent.parent
MODEL = Path.home() / "workspace/job-projects/clingovoice-desktop/models/kokoro-v1.0.onnx"
VOICES = Path.home() / "workspace/job-projects/clingovoice-desktop/models/voices-v1.0.bin"

# (voice, line) — alternating speakers, like a real 2-person meeting.
LINES = [
    ("af_heart", "Welcome everyone. Today we will finalise the launch plan for the new website."),
    ("am_adam", "Thanks Sarah. The launch date is next Friday, so we need everything ready by Thursday."),
    ("af_heart", "The marketing team will prepare the announcement post, and I will send the final prices to the team by Wednesday."),
    ("am_adam", "Good. I will update the pricing page and fix the checkout bug before we go live."),
    ("af_heart", "We also need to review the homepage design. The budget for ads is five thousand rupees for the first month."),
    ("am_adam", "Agreed. We will meet again on Monday to check progress, and I will share the test link tomorrow."),
]


def main() -> None:
    from kokoro_onnx import Kokoro
    kokoro = Kokoro(str(MODEL), str(VOICES))
    out_dir = BASE / "samples"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "meeting-script.txt").write_text(
        "\n".join(f"{v}: {line}" for v, line in LINES) + "\n")
    chunks: list[np.ndarray] = []
    sr = 24000
    for voice, line in LINES:
        samples, _ = kokoro.create(line, voice=voice, speed=1.0, lang="en-us")
        chunks.append(np.asarray(samples, dtype=np.float32))
        chunks.append(np.zeros(int(sr * 0.7), dtype=np.float32))  # pause = turn gap
    audio = np.concatenate(chunks)
    audio = np.clip(audio, -1, 1)
    pcm = (audio * 32767).astype(np.int16)
    path = out_dir / "sample-meeting.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    print(f"Wrote {path} — {len(pcm) / sr:.1f}s, {len(LINES)} turns")


if __name__ == "__main__":
    main()
