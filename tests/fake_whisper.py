#!/usr/bin/env python3
"""Stand-in for whisper-cli used by the tests. Understands -f, -of and ignores
the rest. Writes a canned transcript next to the -of prefix."""
import json
import os
import sys

args = sys.argv[1:]
prefix = args[args.index("-of") + 1]
log = os.environ.get("FAKE_WHISPER_LOG")
if log:
    with open(log, "a") as f:
        f.write(" ".join(args) + "\n")
if os.environ.get("FAKE_WHISPER_MODE") == "chunk":
    data = {"transcription": [{"offsets": {"from": 500, "to": 900}, "text": " word"}]}
else:
    here = os.path.dirname(os.path.abspath(__file__))
    fixture = os.environ.get("FAKE_WHISPER_FIXTURE") or os.path.join(here, "fixtures", "whisper_words.json")
    with open(fixture) as f:
        data = json.load(f)
with open(prefix + ".json", "w") as f:
    json.dump(data, f)
