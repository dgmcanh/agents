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
  [ -f "$t/CACHEDIR.TAG" ] || continue
  kb=$(du -sk "$t" | cut -f1)
  [ "$kb" -gt $((cap * 1048576)) ] || continue
  # a build in the last 30 minutes may still run what it built
  [ -z "$(find "$t" -maxdepth 3 -mmin -30 | head -n 1)" ] || continue
  result=cleaned
  cargo clean --manifest-path "$(dirname "$t")/Cargo.toml" --target-dir "$t" >/dev/null 2>&1 || result="cargo clean failed"
  mkdir -p .workspace && printf '%s\t%s\t%s GB\t%s\n' "$(date '+%F %T')" "$result" $((kb / 1048576)) "$t" >>.workspace/cap-targets.log
done
