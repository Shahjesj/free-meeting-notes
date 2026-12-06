# Free Meeting Notes

**A free, local alternative to Otter.ai Pro (~$17/month).** Upload a meeting
recording and get a searchable transcript with timestamps, speaker turns, an
auto summary, and action items — on your own computer, with no account, no
subscription, and no audio leaving your machine.

> Not affiliated with, endorsed by, or a copy of Otter.ai. All code, UI and
> branding here are original; only the *idea* (meeting notes from audio) is
> shared. Otter.ai is a trademark of Otter.ai, Inc.

![Free Meeting Notes UI](docs/screenshot.png)

## Features

| Feature | Otter.ai Pro | Free Meeting Notes |
|---|---|---|
| Transcribe audio/video | ✅ | ✅ (Whisper, local) |
| Searchable transcript + timestamps | ✅ | ✅ |
| Speaker turns | ✅ (AI diarisation) | ✅ (heuristic — see Limitations) |
| Auto summary | ✅ | ✅ (extractive, local; optional Gemini) |
| Action items | ✅ | ✅ (extracted + deadlines) |
| Export TXT / SRT / VTT / Markdown / PDF | ✅ | ✅ |
| Record live | ✅ | Upload a recording (mic recording planned) |
| Price | ~$17/mo | **Free, forever** |

- **Upload** MP3, WAV, M4A, MP4, WebM, MOV, MKV — decoded with ffmpeg.
- **Transcription** with faster-whisper (`tiny` by default, `base`/`small`
  selectable) — runs on CPU, model downloads once (~75 MB for tiny).
- **Search** all past meetings by title or transcript text.
- **CLI** as well as the web UI: `meeting-notes transcribe meeting.mp3`.

## Install & run

```bash
git clone https://github.com/Shahjesj/free-meeting-notes.git
cd free-meeting-notes
./run.sh            # macOS / Linux — creates venv, installs deps, starts server
# run.bat           # Windows
```

Then open **http://127.0.0.1:8000**. First run downloads the Whisper `tiny`
model once (~75 MB), then works fully offline.

CLI:

```bash
.venv/bin/python -m meeting_notes.cli transcribe samples/sample-meeting.wav
# → samples/sample-meeting-notes/  (transcript.txt/.srt/.vtt, notes.md/.json)
```

Optional: set `GEMINI_API_KEY` for AI-written summaries instead of the
built-in extractive summariser. Everything works without it.

## Verified sample

A 36-second, 2-speaker meeting was generated locally with Kokoro TTS
(`samples/sample-meeting.wav`, script in `samples/meeting-script.txt`) and
transcribed end-to-end with the `tiny` model:

- **Language:** en · **Duration:** 36.0 s · **Words:** 101
- **Transcript accuracy:** 102 of 114 script words present in the transcript
  (89% — the rest are Whisper normalisations, e.g. "five thousand" → "5,000";
  every sentence was captured)
- **Speaker turns:** 5 detected, alternating correctly between the two voices
- **Summary:** "Today we will finalize the launch plan for the new website.
  The launch date is next Friday, so we need everything ready by Thursday…"
- **Action items found:** 5, including "Sarah will send the final prices
  to the team by Wednesday" (deadline detected) and "I will update the
  pricing page and fix the checkout bug"

Full outputs: `samples/sample-notes/`.

## Tests

```bash
.venv/bin/python -m pytest tests/ -q
# 13 passed
```

Tests cover summarisation, action-item extraction, speaker-turn splitting
(including word-timestamp splitting), all five exporters, the SQLite store
(CRUD + search), and the API (health, 404s). No test needs a model download.

## How it works

```
audio/video → ffmpeg (16 kHz mono WAV) → faster-whisper (tiny/base/small)
  → word-timestamped segments → turns split at >0.6 s word gaps
  → extractive summary (sentence scoring) + action-item extraction
  → SQLite store + web UI / CLI / exports
```

## Honest limitations

- **Speaker turns are heuristic**, not neural diarisation: turns split at
  pauses and alternate Speaker 1 / Speaker 2. Correct for two-person
  turn-taking meetings; it will mislabel overlapping speech and meetings
  with 3+ speakers. (pyannote diarisation is a planned upgrade.)
- **Transcription quality** depends on the model: `tiny` is fast and good
  for clear audio; noisy audio or heavy accents need `base`/`small`.
- **Summaries are extractive** (best sentences, in order) unless you set
  `GEMINI_API_KEY`; they don't paraphrase or reason like a cloud LLM.
- **No live microphone recording yet** — upload a recording instead.
- Transcription is synchronous: a 1-hour meeting takes a few minutes on CPU.

## Project layout

```
meeting_notes/   app.py (FastAPI)  transcribe.py  summarize.py
                 exporters.py  store.py  cli.py
static/          index.html (the whole UI, no build step)
tests/           13 pytest tests
samples/         sample-meeting.wav + script + generated notes
docs/            screenshot.png
```

## License

MIT — free for personal and commercial use.
