#!/bin/sh
# Installs the engine kit once per machine: the pinned npm packages, Playwright's WebKit, and geckodriver in bin/.
set -eu
cd "$(dirname "$0")"
GECKO=0.37.1
npm ci --no-audit --no-fund
# Without the variable Playwright deletes the builds it thinks no other project uses, and it can be wrong.
PLAYWRIGHT_SKIP_BROWSER_GC=1 npx playwright install webkit
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) arch=macos-aarch64 ;; Darwin-*) arch=macos ;;
  Linux-aarch64) arch=linux-aarch64 ;; *) arch=linux64 ;;
esac
if ! bin/geckodriver --version 2>/dev/null | grep -q "geckodriver $GECKO "; then
  mkdir -p bin
  curl -fsSL "https://github.com/mozilla/geckodriver/releases/download/v$GECKO/geckodriver-v$GECKO-$arch.tar.gz" | tar -xz -C bin
fi
bin/geckodriver --version | head -1
