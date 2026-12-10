#!/bin/sh
# Print every estimate, date or ownership word in a plan doc; exit 1 on any hit.
# Usage: lint-plan.sh FILE...   |   lint-plan.sh --self-test
set -eu

TIME='points?|estimat(e|es|ed|ion|ions)|capacity|velocity|due|windows?|sprints?|monday|tuesday|wednesday|thursday|friday|saturday|sunday'
DATE='[0-9]{4}-[0-9]{2}-[0-9]{2}'
WHO='teams?|squads?|owners?|owned|assign(s|ed|ee|ees|ment)?|scope[ds]?|committed|held back'

lint() {
  hits=0
  for f in "$@"; do
    out=$(grep -n -i -w -E "$TIME|$WHO" "$f" || true)
    [ -z "$out" ] || { printf '%s\n' "$out" | sed "s|^|$f:word:|"; hits=1; }
    out=$(grep -n -E "$DATE" "$f" || true)
    [ -z "$out" ] || { printf '%s\n' "$out" | sed "s|^|$f:date:|"; hits=1; }
  done
  return $hits
}

if [ "${1:-}" = "--self-test" ]; then
  d=$(mktemp -d); trap 'rm -rf "$d"' EXIT
  printf 'Item 1.2 runs after 1.1.\nThe scopeId field is read.\n' > "$d/clean.md"
  printf 'Due Friday.\nThe team owns it.\nDecided 2026-10-12.\n' > "$d/dirty.md"
  lint "$d/clean.md" >/dev/null && echo "ok   clean file passes" || { echo "FAIL clean file"; exit 1; }
  n=$(lint "$d/dirty.md" | wc -l | tr -d ' ') || true
  [ "$n" = 3 ] && echo "ok   dirty file reports each line" || { echo "FAIL dirty file: $n hits"; exit 1; }
  exit 0
fi

[ $# -ge 1 ] || { echo "usage: lint-plan.sh FILE... | --self-test" >&2; exit 2; }
lint "$@"
