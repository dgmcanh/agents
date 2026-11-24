#!/bin/sh
# Drives hunt_ledger.py on a temp git repo and a temp hunt folder; prints ok or FAIL per check, exits 1 on any FAIL.
H=${H:-$(dirname "$0")/hunt_ledger.py}
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
has() { case "$1" in *"$2"*) return 0;; *) return 1;; esac; }
tab() { printf '%s\n' "$1" | tr '|' '\t'; }
commit() { git -C "$R" add . && git -C "$R" -c user.name=t -c user.email=t@t commit -q -m "$1"; }

R=$T/repo
mkdir -p "$R/svc/src" "$R/other"
printf 'a\n' > "$R/svc/src/pay.controller.ts"
printf 'b\n' > "$R/svc/src/pay.handler.ts"
printf 'c\n' > "$R/svc/src/types.ts"
printf 'u\n' > "$R/svc/src/äö.ts"
printf 't\n' > "$R/svc/src/pay.handler.spec.ts"
printf 'o\n' > "$R/other/x.ts"
git -C "$R" init -q
commit init

HUNT=$T/board/hunt-svc
mkdir -p "$HUNT"

out=$(uv run "$H" manifest "$R/svc" "$HUNT" 2>&1); code=$?
m=$(cat "$HUNT/manifest.tsv" 2>/dev/null)
if [ "$code" = 0 ] && has "$m" "$(tab '-|src/pay.controller.ts')" && has "$m" "$(tab '-|src/pay.handler.ts')" && has "$m" "$(tab '-|src/types.ts')"; then
  ok "manifest lists every tracked file under the target"
else bad "manifest lists every tracked file under the target: exit $code: $out"; fi
if has "$m" "spec.ts" || has "$m" "x.ts"; then bad "manifest leaves out test files and files outside the target: $m"
else ok "manifest leaves out test files and files outside the target"; fi
if has "$m" "$(tab '-|src/äö.ts')"; then ok "manifest writes a non-ASCII file name as it is"
else bad "manifest writes a non-ASCII file name as it is: $m"; fi

HX=$T/board/hunt-x
uv run "$H" manifest "$R/svc" "$HX" --exclude 'src/types.ts' > /dev/null 2>&1
m=$(sed 1d "$HX/manifest.tsv" 2>/dev/null)
if has "$m" "pay.handler.ts" && ! has "$m" "types.ts" && ! has "$m" "spec.ts"; then
  ok "--exclude adds to the test-file globs, never replaces them"
else bad "--exclude adds to the test-file globs, never replaces them: $m"; fi

out=$(uv run "$H" check "$HUNT" 2>&1); code=$?
if [ "$code" = 1 ] && has "$out" "no area: src/pay.controller.ts"; then ok "check fails a file with no area"
else bad "check fails a file with no area: exit $code: $out"; fi

# areas set, then the checkout moves: a new tracked file and a removed one
sed -i.bak 's/^-/A/' "$HUNT/manifest.tsv"
first=$(git -C "$R" rev-parse HEAD)
printf 'n\n' > "$R/svc/src/new.ts"
git -C "$R" rm -q svc/src/types.ts svc/src/äö.ts
commit second
uv run "$H" manifest "$R/svc" "$HUNT" > /dev/null 2>&1
m=$(cat "$HUNT/manifest.tsv")
if has "$m" "commit=$first" && has "$m" "$(tab 'A|src/types.ts')" && ! has "$m" "new.ts"; then
  ok "a second manifest run stays on the first commit and keeps the areas"
else bad "a second manifest run stays on the first commit and keeps the areas: $m"; fi
uv run "$H" manifest "$R/svc" "$HUNT" --head > /dev/null 2>&1
m=$(cat "$HUNT/manifest.tsv")
if has "$m" "$(tab 'A|src/pay.handler.ts')" && has "$m" "$(tab '-|src/new.ts')" && ! has "$m" "types.ts" && ! has "$m" "commit=$first"; then
  ok "manifest --head moves to the new commit: areas kept, the new file with no area, the removed one dropped"
else bad "manifest --head moves to the new commit: areas kept, the new file with no area, the removed one dropped: $m"; fi

AREA=$T/board/hunt-svc-A
write_good() {
  rm -rf "$T/board/hunt-svc-B" "$T/board/hunt-svc-Z"
  mkdir -p "$AREA"
  uv run "$H" manifest "$R/svc" "$HUNT" > /dev/null 2>&1
  sed -i.bak 's/^-/A/' "$HUNT/manifest.tsv"
  tab 'id|kind|entry|where|cases' > "$AREA/entry-points.tsv"
  tab 'E1|route|POST /pay|src/pay.controller.ts:10|P01' >> "$AREA/entry-points.tsv"
  tab 'entry|lens|answer|where|claim|case|outcome' > "$AREA/leads.tsv"
  tab 'E1|rule|lead|src/pay.handler.ts:20|a second pay is booked twice|P02|A-1' >> "$AREA/leads.tsv"
  tab 'E1|money|none||||' >> "$AREA/leads.tsv"
  tab 'path|status|by' > "$AREA/coverage.tsv"
  tab 'src/pay.controller.ts|driven|P01' >> "$AREA/coverage.tsv"
  tab 'src/pay.handler.ts|driven|P02' >> "$AREA/coverage.tsv"
  tab 'src/new.ts|read|constants only' >> "$AREA/coverage.tsv"
  tab 'id|class|severity|verdict|where|what|rule|who|proof|refuter|score' > "$AREA/issues.tsv"
  tab 'A-1|rule|high|valid-impact|src/pay.handler.ts:20|a second pay is booked twice|one booking per order (spec 3.1)|shop checkout|P02|reviewer run 1|96' >> "$AREA/issues.tsv"
  tab 'id|rule|source|area' > "$HUNT/rules.tsv"
  tab 'X1|one booking per order|spec 3.1|A' >> "$HUNT/rules.tsv"
  tab 'id|where|outcome' > "$AREA/rule-answers.tsv"
  tab 'X1|src/pay.handler.ts:20|' >> "$AREA/rule-answers.tsv"
  rm -f "$AREA/callers.tsv"
}
check() { out=$(uv run "$H" check "$HUNT" --lenses rule,money "$@" 2>&1); code=$?; }

write_good; check
if [ "$code" = 0 ] && has "$out" "A: 3 files"; then ok "check passes a complete hunt and prints the area's counts"
else bad "check passes a complete hunt and prints the area's counts: exit $code: $out"; fi
if has "$out" "WARN no issue under lens: money"; then ok "check warns on a lens with no issue"
else bad "check warns on a lens with no issue: $out"; fi

# breaks <label> <expected FAIL text> <sed expression> <file under the board>: one break on a rebuilt fixture
breaks() {
  write_good
  sed -i.bak "$3" "$T/board/$4"
  check
  if [ "$code" = 1 ] && has "$out" "$2"; then ok "check fails $1"; else bad "check fails $1: exit $code: $out"; fi
}
breaks "a file with no coverage row" "no coverage row: src/new.ts" '/new.ts/d' hunt-svc-A/coverage.tsv
breaks "a coverage row for a file outside the manifest" "not in the area: src/ghost.ts" 's|src/new.ts|src/ghost.ts|' hunt-svc-A/coverage.tsv
breaks "a driven file that names no case" "coverage row with no case or reason: src/pay.handler.ts" 's/driven	P02/driven	/' hunt-svc-A/coverage.tsv
breaks "a read file that gives no reason" "coverage row with no case or reason: src/new.ts" 's/constants only//' hunt-svc-A/coverage.tsv
breaks "an unknown coverage status" "unknown status 'seen'" 's/read/seen/' hunt-svc-A/coverage.tsv
breaks "an entry point with no case" "entry point with no case: E1" 's/:10	P01/:10	/' hunt-svc-A/entry-points.tsv
breaks "an entry point of an unknown kind" "unknown kind 'thing': E1" 's/route/thing/' hunt-svc-A/entry-points.tsv
breaks "an entry point declared outside the manifest" "entry point outside the manifest: E1" 's|src/pay.controller.ts:10|src/ghost.ts:10|' hunt-svc-A/entry-points.tsv
breaks "an area with no entry point" "area with no entry point: A" '/E1/d' hunt-svc-A/entry-points.tsv
breaks "an entry point a lens never answered" "no answer: E1 money" '/money/d' hunt-svc-A/leads.tsv
breaks "a lead for an entry point that does not exist" "lead for an unknown entry point: E9" 's/^E1	money/E9	money/' hunt-svc-A/leads.tsv
breaks "a lead with no outcome" "lead with no outcome: E1 rule" 's/	A-1$/	/' hunt-svc-A/leads.tsv
breaks "a lead whose issue does not exist" "lead names a missing issue: A-9" 's/	A-1$/	A-9/' hunt-svc-A/leads.tsv
breaks "an unknown verdict" "unknown verdict 'real'" 's/valid-impact/real/' hunt-svc-A/issues.tsv
breaks "an unknown severity" "unknown severity 'medium': A-1" 's/	high	/	medium	/' hunt-svc-A/issues.tsv
breaks "a valid issue with no refuter" "A-1 has no refuter" 's/reviewer run 1//' hunt-svc-A/issues.tsv
breaks "a valid issue with no proof" "A-1 has no proof" 's/	P02	reviewer/		reviewer/' hunt-svc-A/issues.tsv
breaks "a manifest that misses a file of the commit" "tracked at the commit, not in the manifest: src/new.ts" '/new.ts/d' hunt-svc/manifest.tsv

write_good
mkdir -p "$T/board/hunt-svc-Z"
tab 'id|kind|entry|where|cases' > "$T/board/hunt-svc-Z/entry-points.tsv"
tab 'E7|route|GET /z|src/pay.controller.ts:30|Z01' >> "$T/board/hunt-svc-Z/entry-points.tsv"
check
if [ "$code" = 1 ] && has "$out" "folder of no area: hunt-svc-Z"; then ok "check fails an area folder no manifest row names"
else bad "check fails an area folder no manifest row names: exit $code: $out"; fi

tb=$(printf '\t')
breaks "a lead that ended as a spec question with no issue row" "spec-question is no outcome: E1 rule" "s/${tb}A-1\$/${tb}spec-question/" hunt-svc-A/leads.tsv
breaks "a rule-missing issue with no severity" "A-1 has no severity" "s/${tb}high${tb}valid-impact/${tb}${tb}rule-missing/" hunt-svc-A/issues.tsv
breaks "a rule with no source" "rule with no source: X1" 's/spec 3.1//' hunt-svc/rules.tsv
breaks "a rule with no area" "rule with no area: X1" "s/${tb}A\$/${tb}-/" hunt-svc/rules.tsv
breaks "a rule the area never answered" "rule with no answer: X1" '/^X1/d' hunt-svc-A/rule-answers.tsv
breaks "a rule answered with neither a path:line nor no branch" "rule with an unknown where 'none': X1" 's|src/pay.handler.ts:20|none|' hunt-svc-A/rule-answers.tsv
breaks "a rule with no branch that names no issue" "rule with no branch names no issue: X1" 's|src/pay.handler.ts:20|no branch|' hunt-svc-A/rule-answers.tsv

write_good
rm "$HUNT/rules.tsv"
check
if [ "$code" = 1 ] && has "$out" "no rules.tsv"; then ok "check fails a hunt with no rules.tsv"
else bad "check fails a hunt with no rules.tsv: exit $code: $out"; fi

write_good
sed -i.bak 's/valid-impact/rule-missing/' "$AREA/issues.tsv"
sed -i.bak "s|src/pay.handler.ts:20${tb}\$|no branch${tb}A-1|" "$AREA/rule-answers.tsv"
check
if [ "$code" = 0 ] && has "$out" "rule-missing 1"; then ok "check passes a rule-missing issue that a rule with no branch names"
else bad "check passes a rule-missing issue that a rule with no branch names: exit $code: $out"; fi
if has "$out" "WARN driven by one case: src/pay.controller.ts"; then ok "check warns on a file driven by one case"
else bad "check warns on a file driven by one case: $out"; fi

# the contract lens needs a caller row; the data lens is asked of records and config keys only
write_more() {
  write_good
  tab 'K1|record|mandates collection|src/new.ts:1|Q01' >> "$AREA/entry-points.tsv"
  tab 'E1|contract|none||||' >> "$AREA/leads.tsv"
  tab 'K1|data|none||||' >> "$AREA/leads.tsv"
  tab 'entry|caller|sends' > "$AREA/callers.tsv"
  tab 'E1|shop/src/checkout.ts:40|amount, iban; omits: address' >> "$AREA/callers.tsv"
}
more() { out=$(uv run "$H" check "$HUNT" --lenses rule,money,contract,data 2>&1); code=$?; }
write_more; more
if [ "$code" = 0 ]; then ok "check passes a record asked only the data lens and an entry point with a caller row"
else bad "check passes a record asked only the data lens and an entry point with a caller row: exit $code: $out"; fi
write_more; sed -i.bak '/^E1/d' "$AREA/callers.tsv"; more
if [ "$code" = 1 ] && has "$out" "no caller row: E1"; then ok "check fails a contract answer with no caller row"
else bad "check fails a contract answer with no caller row: exit $code: $out"; fi
write_more; sed -i.bak '/^E1/d' "$AREA/callers.tsv"; sed -i.bak "s/contract${tb}none/contract${tb}n\/a/" "$AREA/leads.tsv"; more
if [ "$code" = 0 ]; then ok "check passes a contract answer of n/a with no caller row"
else bad "check passes a contract answer of n/a with no caller row: exit $code: $out"; fi
write_more; sed -i.bak '/^K1/d' "$AREA/leads.tsv"; more
if [ "$code" = 1 ] && has "$out" "no answer: K1 data" && ! has "$out" "no answer: K1 rule" && ! has "$out" "no answer: E1 data"; then ok "check fails a record the data lens never answered"
else bad "check fails a record the data lens never answered: exit $code: $out"; fi
write_more; sed -i.bak "s/${tb}Q01\$/${tb}gap/" "$AREA/entry-points.tsv"; more
if [ "$code" = 0 ] && has "$out" "WARN gap: no read of K1"; then ok "check lists a record with no read path as a gap and still passes"
else bad "check lists a record with no read path as a gap and still passes: exit $code: $out"; fi

write_good
sed -i.bak 's/read	constants only/gap	no case reaches it/' "$AREA/coverage.tsv"
check
if [ "$code" = 0 ] && has "$out" "WARN gap: src/new.ts"; then ok "check lists a gap and still passes"
else bad "check lists a gap and still passes: exit $code: $out"; fi

# area B exists in the manifest and has no folder yet
write_good
sed -i.bak 's/^A	src\/new.ts/B	src\/new.ts/' "$HUNT/manifest.tsv"
sed -i.bak '/new.ts/d' "$AREA/coverage.tsv"
check
if [ "$code" = 1 ] && has "$out" "area B: no folder hunt-svc-B"; then ok "check fails an area with no folder"
else bad "check fails an area with no folder: exit $code: $out"; fi
check --area A
if [ "$code" = 0 ] && has "$out" "A: 2 files" && ! has "$out" "area B"; then ok "check --area A passes while area B is unfinished"
else bad "check --area A passes while area B is unfinished: exit $code: $out"; fi

out=$(uv run "$H" --help 2>&1); code=$?
if [ "$code" = 0 ] && has "$out" "usage: hunt_ledger.py"; then ok "--help prints the usage and exits 0"
else bad "--help prints the usage and exits 0: exit $code: $out"; fi

exit $fail
