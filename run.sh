#!/bin/bash
# Free Meeting Notes — run the web app
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m meeting_notes
