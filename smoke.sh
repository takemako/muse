#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

BASE_URL="${1:?Usage: ./smoke.sh https://<your-apprun-url>}"
BASE_URL="${BASE_URL%/}"

if [ ! -f key.txt ]; then
    echo "key.txt not found" >&2
    exit 1
fi
KEY="$(tr -d '\r\n' < key.txt)"

echo "1) GET ${BASE_URL}/health"
HEALTH_CODE="$(curl -s -o /dev/null -w "%{http_code}" "${BASE_URL}/health")"
echo "   -> HTTP ${HEALTH_CODE}"

echo "2) POST ${BASE_URL}/tts (without key -> expect 401)"
NOKEY_CODE="$(curl -s -o /dev/null -w "%{http_code}" -X POST -H "Content-Type: application/json" -d '{"text":"test"}' "${BASE_URL}/tts")"
echo "   -> HTTP ${NOKEY_CODE}"

echo "3) POST ${BASE_URL}/tts (with X-Key -> expect 200 & MP3 >= 5000 bytes)"
TMP_MP3="$(mktemp /tmp/muse_tts_smoke.XXXXXX.mp3)"
trap 'rm -f "$TMP_MP3"' EXIT
OK_CODE="$(curl -s -o "$TMP_MP3" -w "%{http_code}" -X POST \
    -H "Content-Type: application/json" \
    -H "X-Key: ${KEY}" \
    -d '{"text":"こんにちは。さくらのクラウドから読み上げテストです。"}' \
    "${BASE_URL}/tts")"
BYTES="$(wc -c < "$TMP_MP3" | tr -d ' ')"
echo "   -> HTTP ${OK_CODE}, ${BYTES} bytes"
file "$TMP_MP3"

if [ "$HEALTH_CODE" != "200" ] || [ "$NOKEY_CODE" != "401" ] || [ "$OK_CODE" != "200" ] || [ "$BYTES" -lt 5000 ]; then
    echo "SMOKE TEST FAILED" >&2
    exit 1
fi
echo "SMOKE TEST PASSED!"
