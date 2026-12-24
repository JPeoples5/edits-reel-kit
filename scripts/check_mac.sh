#!/bin/bash
# Reel Kit: check that this Mac is ready. Prints one line per check:
#   OK   name: detail
#   FIX  name: what is wrong -> how to fix it in plain words
# Exit code: 0 everything needed is ready, 1 something needs fixing,
#            3 not a Mac (this kit only works on a Mac).
# Usage: check_mac.sh [--help]

if [ "$1" = "--help" ] || [ "$1" = "-h" ]; then
  sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
fi

if [ "$(uname -s)" != "Darwin" ]; then
  echo "This kit only works on a Mac (Instagram Edits automation runs on the Mac app)."
  echo "You are on: $(uname -s). Nothing was checked."
  exit 3
fi

REELS_HOME="${REELKIT_HOME:-$HOME/Movies/Reels}"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$REELS_HOME/.tools/bin"
bad=0
ok()  { echo "OK   $1: $2"; }
fix() { echo "FIX  $1: $2 -> $3"; bad=1; }

# 1. Apple silicon (also catches a Terminal running under Rosetta)
if [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = "1" ]; then
  ok "Apple silicon" "yes (M-series chip)"
else
  fix "Apple silicon" "this Mac has an Intel chip" "Edits automation needs a Mac with an M1 chip or newer"
fi

# 2. macOS 15.1 or newer
ver="$(sw_vers -productVersion 2>/dev/null)"
major="${ver%%.*}"; rest="${ver#*.}"; minor="${rest%%.*}"
[ "$major" = "$ver" ] && minor=0
case "$major" in ''|*[!0-9]*) major=0 ;; esac
case "$minor" in ''|*[!0-9]*) minor=0 ;; esac
if [ "$major" -gt 15 ] || { [ "$major" -eq 15 ] && [ "$minor" -ge 1 ]; }; then
  ok "macOS" "$ver"
else
  fix "macOS" "version is ${ver:-unknown}" "update to macOS 15.1 or newer: Apple menu > System Settings > General > Software Update"
fi

# 3. The Edits app
edits="$(ls -d /Applications/*Edits*.app "$HOME"/Applications/*Edits*.app 2>/dev/null | head -1)"
if [ -n "$edits" ]; then
  ok "Edits app" "$edits"
else
  fix "Edits app" "not found in Applications" "download Edits from https://edits.instagram.com/desktop/ , open it once and sign in with Instagram"
fi

# 4. Is the Edits automation server switched on? (informational: needs no password)
code="$(curl -s -m 3 -o /dev/null -w '%{http_code}' http://127.0.0.1:19501/mcp 2>/dev/null)"
if [ -n "$code" ] && [ "$code" != "000" ]; then
  ok "Edits automation server" "answering on this Mac (port 19501)"
else
  echo "NOTE Edits automation server: not answering yet -> open Edits, click your profile picture (top right), Automation, turn on Enable automation server"
fi

# 5. Homebrew (the easy way to install the other tools)
if command -v brew >/dev/null 2>&1; then
  ok "Homebrew" "$(command -v brew)"
else
  echo "NOTE Homebrew: not installed -> needed once to install ffmpeg. Setup will show you the one line to paste into Terminal."
fi

# 6. Python 3 (the scripts use it; macOS may ask to install Command Line Tools the first time)
if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
  ok "Python 3" "$(python3 --version 2>&1)"
else
  fix "Python 3" "python3 is missing or too old (or Command Line Tools are not installed)" "in Terminal run: xcode-select --install   (click Install, wait, then try again)"
fi

# 7. ffmpeg and ffprobe
if command -v ffmpeg >/dev/null 2>&1 && command -v ffprobe >/dev/null 2>&1; then
  ok "ffmpeg" "$(command -v ffmpeg)"
else
  fix "ffmpeg" "not installed" "run scripts/install_tools.sh (it installs ffmpeg with Homebrew)"
fi

# 8. A transcription tool and a model file
wc=""
for n in whisper-cli whisper-cpp; do
  if command -v "$n" >/dev/null 2>&1; then wc="$(command -v "$n")"; break; fi
done
if [ -n "$wc" ]; then
  ok "Transcription tool" "$wc"
else
  fix "Transcription tool" "whisper.cpp is not installed" "run scripts/install_tools.sh (it installs whisper-cpp with Homebrew)"
fi
model="$(ls "$REELS_HOME"/.tools/models/ggml-*.bin 2>/dev/null | head -1)"
if [ -n "$model" ]; then
  ok "Transcription model" "$model"
else
  fix "Transcription model" "no speech model downloaded" "run scripts/install_tools.sh (it downloads an English speech model, about 470 MB)"
fi

# 9. Working folder
if [ -d "$REELS_HOME" ]; then
  ok "Working folder" "$REELS_HOME"
else
  echo "NOTE Working folder: $REELS_HOME does not exist yet -> setup creates it (Edits can only open files inside your Movies folder)"
fi

echo
if [ "$bad" -eq 0 ]; then echo "All set."; else echo "Some items need fixing (lines starting with FIX)."; fi
exit "$bad"
