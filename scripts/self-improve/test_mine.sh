#!/bin/sh
# Runs `mine.py confidence` over scratch transcripts; FAIL lines and exit 1 on any.
M=$(cd "$(dirname "$0")" && pwd)/mine.py
T=$(mktemp -d); WS=$T/ws; mkdir -p "$WS"
SLUG=$(cd "$WS" && pwd -P | sed 's#[/.]#-#g'); P=$T/home/.claude/projects/$SLUG; mkdir -p "$P"
fail=0
has() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "ok   $2"; else echo "FAIL $2: no line matching '$1'"; fail=1; fi; }
user() { python3 -c 'import json,sys; print(json.dumps({"type":"user","message":{"role":"user","content":sys.argv[1]}}))' "$1"; }
say() { python3 -c 'import json,sys; print(json.dumps({"type":"assistant","message":{"content":[{"type":"text","text":sys.argv[1]}]}}))' "$1"; }
{
  user "q1"; say "Answer.
**Confidence:** 90 — ran it"; user "thanks, next"
  say "Answer 2.
**Confidence:** 60 — from memory"; user "that's wrong, it uses Rush"
  say "Answer 3.
**Confidence:** 95 — ran it"; user "<task-notification>done</task-notification>"; say "Status."; user "go on"
  say "Answer 4, no line."; user "ok"
  say "Findings:
- **Confidence:** 95 — first finding
**Confidence:** 55 — the lowest"; user "No, go ahead and post them"
  say "Quote:
\`\`\`
**Confidence:** 99 — quoted
\`\`\`
**Confidence:** 70 — read part"; user "that’s not it"
  say "**Confidence:** 9/10 — out of ten"; user "fine"
  say "Answer 5.
**Confidence:** 80 — read it"
} > "$P/a.jsonl"
sleep 1; user "this session" > "$P/b.jsonl"
OUT=$(cd "$WS" && HOME=$T/home python3 "$M" confidence 10)
has '^scored replies: 5 ' "only replies with a score and a next prompt count"
has '^50-69 +2 +58 +50%$' "the last line of a reply is its score, and a go-ahead is not a miss"
has '^70-84 +1 +70 +0%$' "a line in a code fence does not count, and a curly apostrophe still marks a miss"
has '^85-94 +1 +90 +100%$' "a reply followed by a plain prompt is kept"
has '^95-100 +1 +95 +100%$' "a notification between reply and prompt does not end the pair"
has '^Brier 0\.213, constant guess at the kept rate 0\.240$' "the Brier score and its baseline"
has "that's wrong, it uses Rush" "the correction is printed for review"
if printf '%s\n' "$OUT" | grep -q 'No, go ahead'; then echo "FAIL a go-ahead is printed as a correction"; fail=1; else echo "ok   a go-ahead is not printed as a correction"; fi
rm -rf "$T"; exit $fail
