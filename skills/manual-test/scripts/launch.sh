#!/bin/bash
# Launch Chrome for Testing for a check without taking focus. See SKILL.md for usage.
# launch.sh --port N [--dist DIR] [--headed] [--url URL]
set -euo pipefail

CFT_APP="$HOME/.cache/puppeteer/chrome/mac_arm-151.0.7922.138/chrome-mac-arm64/Google Chrome for Testing.app"
PORT=""; DIST=""; HEADED=0; URL=""

while [ $# -gt 0 ]; do
  case "$1" in
    --port) PORT="$2"; shift 2 ;;
    --dist) DIST="$2"; shift 2 ;;
    --headed) HEADED=1; shift ;;
    --url) URL="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$PORT" ] || { echo "--port is required" >&2; exit 2; }
[ -d "$CFT_APP" ] || { echo "Chrome for Testing missing. Install: npx -y @puppeteer/browsers install chrome@151 --path ~/.cache/puppeteer" >&2; exit 1; }
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "port $PORT already in use — another tester owns it, pick your own" >&2; exit 1
fi

UDD=$(mktemp -d)
# every flag here has a reason; see the skill's "Flags" table before removing one
FLAGS=(
  --user-data-dir="$UDD"
  --remote-debugging-port="$PORT"
  --use-mock-keychain            # else macOS SecurityAgent prompt steals focus
  --password-store=basic
  --no-first-run
  --window-size=1440,900
  --no-default-browser-check
  --disable-features=MediaRouter
  --disable-backgrounding-occluded-windows
  --disable-renderer-backgrounding
  --disable-background-timer-throttling
)
[ -n "$DIST" ] && FLAGS+=(--load-extension="$DIST")

if [ "$HEADED" = 1 ]; then
  # --no-startup-window: a startup window activates the app; a background target does not
  open -g -j -n -a "$CFT_APP" --args --no-startup-window "${FLAGS[@]}"
else
  "$CFT_APP/Contents/MacOS/Google Chrome for Testing" --headless=new "${FLAGS[@]}" \
    >"$UDD/chrome.log" 2>&1 &
  echo "PID=$!"
fi

curl -s --retry-connrefused --retry 30 --retry-delay 1 "http://127.0.0.1:$PORT/json/version" >/dev/null \
  || { echo "browser never opened the debugging port; log: $UDD/chrome.log" >&2; exit 1; }

echo "PORT=$PORT"
echo "UDD=$UDD"
[ "$HEADED" = 1 ] && echo "PID=$(pgrep -f "remote-debugging-port=$PORT" | head -1)"

if [ -n "$DIST" ]; then
  node "$(dirname "$0")/cdp.mjs" "$PORT" extid "$DIST"
fi
[ -n "$URL" ] && node "$(dirname "$0")/cdp.mjs" "$PORT" open "$URL"
exit 0
