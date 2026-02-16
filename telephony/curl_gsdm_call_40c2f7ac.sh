#!/bin/bash
# Resend the exact payload for GSDM call 40c2f7acff175f7cd404db4682171a2g
# (the one that got 500 from RxOne). Replace YOUR_AUTH_TOKEN if the endpoint requires auth.
# RxOne webhook: same URL and auth for GSDM and GIVA; only user_id and agent_id differ per agent.
# URL:  https://prod-us.rxone.app/api/fast/rova/webhook/save/interaction
# Auth: Basic (same for gsdm and giva)
#
# Usage:
#   ./curl_gsdm_call_40c2f7ac.sh
#   ./curl_gsdm_call_40c2f7ac.sh "$URL" "Basic ..."

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAYLOAD_FILE="$SCRIPT_DIR/../data/gsdm/si/call_40c2f7acff175f7cd404db4682171a2g_20260216_051540_si.json"
URL="${1:-https://prod-us.rxone.app/api/fast/rova/webhook/save/interaction}"
AUTH="${2:-Basic cnhfdGVzdF9jNmFmYjY1MzdjMTQ6RlIvVjBJNFJpUk9ua05FVW90ald6OTJCaER2NzMzbVVhWldvTW5uMG5EZjR3alMvTzB0c1pvVDVZZ2xNS3J1Tldmd2JvNzFraHJEQ1pCV2NNejlPdlE9PQ==}"

if [ -f "$PAYLOAD_FILE" ]; then
  CURL_AUTH=()
  [ -n "$AUTH" ] && CURL_AUTH=(-H "Authorization: $AUTH")
  curl -s -w "\n\nHTTP_STATUS:%{http_code}\n" -X POST "$URL" \
    -H "Content-Type: application/json" \
    -H "Accept: application/json" \
    -H "User-Agent: KiaVoiceAgent/1.0" \
    "${CURL_AUTH[@]}" \
    -d @"$PAYLOAD_FILE"
else
  echo "Payload file not found: $PAYLOAD_FILE"
  exit 1
fi
