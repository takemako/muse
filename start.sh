#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f key.txt ]; then
    echo "key.txt not found" >&2
    exit 1
fi
export MUSE_TTS_KEY="$(tr -d '\r\n' < key.txt)"
export MUSE_TTS_VOICE="${MUSE_TTS_VOICE:-ja-JP-NanamiNeural}"
export PORT="${PORT:-8020}"
exec .venv/bin/python server.py
