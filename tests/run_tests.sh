#!/bin/bash
# Run every Reel Kit test. Needs python3 and ffmpeg/ffprobe (a fake transcriber
# stands in for whisper-cpp). Safe to run anywhere: it only writes to a temp folder.
set -u
cd "$(dirname "$0")/.." || exit 1
status=0

echo "== shell syntax"
for f in scripts/*.sh tests/*.sh; do
  bash -n "$f" || { echo "syntax error in $f"; status=1; }
done
if command -v shellcheck >/dev/null 2>&1; then
  echo "== shellcheck"
  shellcheck scripts/*.sh tests/*.sh || status=1
else
  echo "(shellcheck not installed, skipped)"
fi

echo "== python syntax"
for f in scripts/*.py tests/*.py; do
  python3 - "$f" <<'PY' || status=1
import ast, sys
ast.parse(open(sys.argv[1]).read(), sys.argv[1])
PY
done

echo "== JSON files"
for f in .claude-plugin/plugin.json .claude-plugin/marketplace.json tests/fixtures/*.json; do
  python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$f" || { echo "bad JSON: $f"; status=1; }
done

echo "== unit and end-to-end tests"
python3 -m unittest discover -s tests -v || status=1

if [ "$status" -eq 0 ]; then echo "ALL TESTS PASSED"; else echo "SOME TESTS FAILED"; fi
exit "$status"
