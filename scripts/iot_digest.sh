#!/bin/bash
set -euo pipefail

PROJECT_DIR="/Users/berloga/Documents/GitHub/IoT_News"
PY="/Users/berloga/.hermes/hermes-agent/venv/bin/python3"
LOG="/Users/berloga/.hermes/scripts/iot_digest.log"
SSL_CERT_FILE="$($PY -c 'import certifi; print(certifi.where())' 2>/dev/null || true)"
[[ -n "$SSL_CERT_FILE" ]] && export SSL_CERT_FILE

cd "$PROJECT_DIR"
"$PY" scripts/iot_digest_podcast.py \
  --date yesterday \
  --version v1_qwen \
  --backend qwen \
  --approve-tts \
  --offline-script \
  --force > "$LOG" 2>&1

RUN_DIR="$(tail -n 1 "$LOG")"
EPISODE="$(find "$RUN_DIR/audio" -maxdepth 1 -type f -name '*.mp3' | head -1)"
ANNOTATION="$RUN_DIR/archive/episode_annotation.json"
COVER="$RUN_DIR/archive/cover.svg"
if [[ -s "$EPISODE" ]]; then
  if [[ -s "$ANNOTATION" ]]; then
    "$PY" - "$ANNOTATION" <<'PY'
import json, sys
a = json.load(open(sys.argv[1], encoding='utf-8'))
print(f"🎙️ {a['title']}\n\n{a['short_description']}\n")
print(a.get('show_notes', ''))
PY
  fi
  [[ -s "$COVER" ]] && printf 'MEDIA:%s\n' "$COVER"
  printf 'MEDIA:%s\n' "$EPISODE"
elif grep -q '"status": "no_new_items"' "$RUN_DIR/run.json" 2>/dev/null; then
  printf 'IoT digest: no new publishable items for %s\n' "$(basename "$(dirname "$RUN_DIR")")"
else
  tail -40 "$LOG"
  exit 1
fi
