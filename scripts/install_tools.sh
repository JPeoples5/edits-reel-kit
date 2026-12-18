#!/bin/bash
# Reel Kit: install the helper tools. Never uses sudo.
#   - ffmpeg and whisper-cpp through Homebrew (if Homebrew is installed)
#   - a small English speech model into ~/Movies/Reels/.tools/models/
#   - the working folders under ~/Movies/Reels
# If Homebrew is missing it prints the one line to paste and stops (exit 10);
# run this again afterwards.
#
# Usage: install_tools.sh [--dry-run] [--no-model] [--model small.en|base.en] [--help]
#   --dry-run   show what would happen, change nothing
#   --no-model  skip the model download
#   --model     small.en (default, about 470 MB, better on names and street names)
#               or base.en (the quick option, about 150 MB, less accurate on names)
# Exit codes: 0 done, 10 Homebrew needed first, 3 not a Mac, 1 a step failed.

DRY=0; NOMODEL=0; MODEL_NAME="small.en"
while [ $# -gt 0 ]; do
  case "$1" in
    --help|-h) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --dry-run) DRY=1 ;;
    --no-model) NOMODEL=1 ;;
    --model) shift; MODEL_NAME="$1" ;;
    *) echo "Unknown option: $1 (try --help)"; exit 2 ;;
  esac
  shift
done

if [ "$(uname -s)" != "Darwin" ]; then
  echo "This kit only works on a Mac. Nothing was installed."
  exit 3
fi

REELS_HOME="${REELKIT_HOME:-$HOME/Movies/Reels}"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"
say() { echo "== $*"; }
doit() { if [ "$DRY" -eq 1 ]; then echo "   (dry run) $*"; else "$@"; fi; }

say "Working folders in $REELS_HOME"
for d in profile samples projects .tools/models; do doit mkdir -p "$REELS_HOME/$d"; done

if ! command -v brew >/dev/null 2>&1; then
  cat <<'MSG'
Homebrew is not installed. It is the standard Mac tool installer, and it is
needed once. Open Terminal, paste this ONE line, press Return, and follow what
it says (it will ask for your Mac password itself, which is normal):

  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

When it finishes, it prints two "Next steps" lines to run. Run those too, then
come back and run setup again.
MSG
  exit 10
fi

for pkg in ffmpeg whisper-cpp; do
  tool="$pkg"; [ "$pkg" = "whisper-cpp" ] && tool="whisper-cli"
  if command -v "$tool" >/dev/null 2>&1; then
    say "$pkg already installed"
  else
    say "Installing $pkg with Homebrew (a few minutes)"
    doit brew install "$pkg" || { echo "brew install $pkg failed. Copy the message above and send it to the person who set this up."; exit 1; }
  fi
done

if [ "$NOMODEL" -eq 0 ]; then
  MODEL="$REELS_HOME/.tools/models/ggml-$MODEL_NAME.bin"
  URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-$MODEL_NAME.bin"
  if [ -s "$MODEL" ]; then
    say "Speech model already downloaded: $MODEL"
  else
    case "$MODEL_NAME" in
      small.en) SIZE_WORDS="about 470 MB, roughly half a gigabyte" ;;
      base.en) SIZE_WORDS="about 150 MB" ;;
      *) SIZE_WORDS="a few hundred MB" ;;
    esac
    say "Downloading the speech model ($MODEL_NAME, $SIZE_WORDS) to $MODEL. This can take a few minutes."
    if [ "$DRY" -eq 1 ]; then
      echo "   (dry run) curl -L --fail -o \"$MODEL.part\" $URL"
    else
      if curl -L --fail --progress-bar -o "$MODEL.part" "$URL"; then
        # a real model is at least tens of MB; a tiny file is an error page
        size=$(wc -c < "$MODEL.part" | tr -d ' ')
        if [ "$size" -gt 50000000 ]; then mv "$MODEL.part" "$MODEL"; else rm -f "$MODEL.part"; echo "Download looked wrong (too small). Check your internet and run again."; exit 1; fi
      else
        rm -f "$MODEL.part"; echo "Model download failed. Check your internet and run again."; exit 1
      fi
    fi
  fi
fi

say "Done. Run scripts/check_mac.sh to confirm."
exit 0
