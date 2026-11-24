#!/bin/sh
# `cargo clean` each cargo target/ under source/ and .workspace/.wt that is over the cap and idle; the next build refills it.
# Usage: cap-targets.sh <workspace-root> [cap-GB]. One line per clean goes to <root>/.workspace/cap-targets.log.
set -eu
cd "$1"
cap=${2:-30}
dirs=""
for d in source .workspace/.wt; do [ -d "$d" ] && dirs="$dirs $d"; done
[ -n "$dirs" ] || exit 0

# shellcheck disable=SC2086
find $dirs \( -name node_modules -o -name .git \) -prune -o -type d -name target -prune -print 2>/dev/null |
while IFS= read -r t; do
  # cargo owns it: its tag, or its rustc cache where a folder made before cargo got no tag
  [ -f "$t/CACHEDIR.TAG" ] || [ -f "$t/.rustc_info.json" ] || continue
  kb=$(du -sk "$t" | cut -f1)
  [ "$kb" -gt $((cap * 1048576)) ] || continue
  # a build in the last 30 minutes may still run what it built
  [ -z "$(find "$t" -maxdepth 3 -mmin -30 | head -n 1)" ] || continue
  result=cleaned
  m="$(dirname "$t")/Cargo.toml"
  own=$(cargo metadata --format-version 1 --no-deps --manifest-path "$m" 2>/dev/null | sed -n 's/.*"target_directory":"\([^"]*\)".*/\1/p')
  # cargo refuses --target-dir on a folder with no CACHEDIR.TAG, so the tree's own target/ is cleaned as its default
  if [ "$own" = "$(cd "$t" && pwd -P)" ]; then
    cargo clean --manifest-path "$m" >/dev/null 2>&1 || result="cargo clean failed"
  else
    cargo clean --manifest-path "$m" --target-dir "$t" >/dev/null 2>&1 || result="cargo clean failed"
  fi
  mkdir -p .workspace && printf '%s\t%s\t%s GB\t%s\n' "$(date '+%F %T')" "$result" $((kb / 1048576)) "$t" >>.workspace/cap-targets.log
done
