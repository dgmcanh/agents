#!/bin/sh
# Drives board.py on a temp board.db through add, mv, log, land, prs, view, json, check and rm; prints FAIL lines and exits 1 on any.
B=${B:-$(dirname "$0")/board.py}
T=$(mktemp -d); R=$T/board
unset CLAUDE_CODE_SESSION_ID
b() { uv run "$B" --root "$R" "$@"; }
q() { sqlite3 "$R/board.db" "$1"; }
f() { b show "$1" | sed -n "s/^$2: //p" | head -n 1; }
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
ok "$(b ls | wc -l | tr -d ' ')" "0" "ls on a board with no database prints nothing"
b add t b 1.1 --title 'first item' > /dev/null; ok $? 0 "add exits 0"
b add t b D-1 --title 'a defect' --kind defect --fixes 1.1 > /dev/null
ok "$(q "select id, title from topic; select topic, id, folder from block" | tr '\n' ' ')" "t|t t|b|b " "a topic row and a block row exist with the id as title"
ok "$(find "$R" -name '*.md' -o -name _status -o -name .lock | wc -l | tr -d ' ')" "0" "no item.md, _status or .lock is written"
ok "$(f 1.1 status)" "todo" "a new item is todo"
ok "$(f D-1 fixes)" "1.1" "a defect carries fixes"
b add t b N-1 --title 'noted' --note 'why it exists' > /dev/null
ok "$(b show N-1 | grep -c 'todo: added: why it exists')" "1" "add at todo keeps its note in the log"
b add t other 1.1 --title dup > /dev/null 2>&1; ok $? 1 "an id taken in another block is refused"
ok "$(b add t2 b 1.1 --title dup 2>&1 | grep -c '1.1 exists on t/b')" "1" "the refusal names where the id is"
b add t2 b board.1.1 --title 'a plan row with its topic' > /dev/null; ok $? 0 "a topic-prefixed row id is accepted"
b mv 1.1 in-progress --owner dev > /dev/null; ok $? 0 "mv exits 0"
ok "$(f 1.1 status)" "in progress" "mv stores the hyphen form with a space"
ok "$(f 1.1 owner)" "dev" "mv sets the owner"
ok "$(b show 1.1 | grep -c '^- .* in progress (dev)$')" "1" "mv appends a log line"
b mv 1.1 "In Progress" > /dev/null; ok "$(b show 1.1 | grep -c '^- .* in progress')" "2" "the space form and any case are the same status"
b mv 1.1 in-progress --pr https://g/p/1 > /dev/null; b mv 1.1 in-progress --pr https://g/p/2 > /dev/null
b mv 1.1 in-progress --drop-pr https://g/p/1 > /dev/null; ok "$(f 1.1 pr)" "https://g/p/2" "mv --drop-pr removes that url and keeps the rest"
b mv 1.1 in-progress --drop-pr https://g/p/9 > /dev/null 2>&1; ok $? 1 "mv --drop-pr of a url the item lacks is refused"
b land abc123 1.1 > /dev/null; ok $? 0 "land exits 0"
ok "$(f 1.1 landed)" "abc123" "land records the commit"
ok "$(f 1.1 status)/$(f 1.1 reason)" "in review/testing" "land sets in review with reason testing"
b show 1.1 > "$T/before"; b mv 1.1 done > /dev/null 2>&1; ok $? 1 "done with no evidence is refused"
ok "$(b mv 1.1 done 2>&1 | grep -c '^1.1: done needs its proof')" "1" "the refusal names the item"
ok "$(b show 1.1 | cmp -s - "$T/before" && echo same)" "same" "a refused done leaves the item alone"
mkdir -p "$R/artifacts/t/b/1.1/evidence"; b mv 1.1 done > /dev/null 2>&1; ok $? 1 "done with an empty evidence/ is refused"
ok "$(b mv 1.1 dropped 2>&1 | grep -c 'not a status; one of todo, on hold, in progress, in review, done')" "1" "a retired status is refused naming the statuses"
ok "$(b mv 1.1 done --reason nonsense 2>&1 | grep -c 'not a reason of done; none or wont do, duplicate, spec, known')" "1" "a reason outside the list is refused naming the list"
b mv 1.1 on-hold --reason testing > /dev/null 2>&1; ok $? 1 "a reason of another status is refused"
ok "$(b show 1.1 | cmp -s - "$T/before" && echo same)" "same" "a refused status or reason leaves the item alone"
q "update item set status = 'done', reason = '' where id = '1.1'"
b check > "$T/check" 2>&1; ok $? 1 "a done item with no evidence fails check"
ok "$(b ls | tail -1)" "(check fails: 1; board.py check lists them)" "ls ends with the fault count while check fails"
mkdir -p "$R/artifacts/t/b/1.1/artifacts/evidence"; touch "$R/artifacts/t/b/1.1/artifacts/evidence/a.png"
b check > "$T/check" 2>&1; ok "$?:$(grep -c "^t/b/1.1/artifacts: an artifacts/ folder inside artifacts/" "$T/check")" "1:1" "proof in an artifacts/ folder inside an item fails check"
rm -r "$R/artifacts/t/b/1.1/artifacts"; touch "$R/artifacts/t/b/1.1/evidence/a.png"
b check > "$T/check" 2>&1; ok $? 0 "done with evidence/ passes check"
ok "$(b ls | grep -c '^(check fails')" "0" "ls shows no fault count once check passes"
q "update item set reason = 'testing' where id = '1.1'"; b check > "$T/check" 2>&1; ok $? 1 "a reason outside its status's list fails check"
q "update item set reason = '' where id = '1.1'"
b add t b2 1.1 --title 'same number, other block' > /dev/null 2>&1; ok $? 1 "the same id in another block of the topic is refused"
ok "$(b show b/1.1 | grep '^title:')" "title: first item" "<block>/<id> still resolves"
ok "$(b show t/b/1.1 | grep '^title:')" "title: first item" "<topic>/<block>/<id> still resolves"
b show b2/1.1 > /dev/null 2>&1; ok $? 1 "a scope that holds no such item is refused"
b show 1.1 | grep -q '^title: first item' && echo "ok   show prints the item" || { echo "FAIL show"; fail=1; }
sqlite3 "$R/board.db" "update topic set title = 'Topic T', docs = 'docs/t', jira = 'K-1' where id = 't'"
ok "$(b topic t | tr '\n' '|')" "id: t|title: Topic T|docs: docs/t|jira: K-1|block: b (b) b|" "topic prints the topic's fields and its blocks"
b topic nope > /dev/null 2>&1; ok $? 1 "topic on an unknown topic exits 1"
b json | uv run python -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if len(d)==4 and d[0]["topic"]=="t" and d[0]["path"]=="t/b/1.1" and d[0]["log"][0].endswith("todo: added") else 1)'; ok $? 0 "json parses with every item, its path and its log"
echo 'hand-written' > "$R/artifacts/t/b/1.1/notes.md"; b view; b check > "$T/check" 2>&1; ok $? 0 "a hand-written file in the item folder passes check"
ok "$(b ls --status done | awk '{print $4}')" "1.1" "ls filters by status"
b ls --status bogus > /dev/null 2>&1; ok $? 1 "ls --status with a word that is no status exits 1"
b add t b 2.1 --title 'started now' --status in-progress --owner me > /dev/null
ok "$(f 2.1 status)/$(f 2.1 owner)" "in progress/me" "add can start the item in one call"
ok "$(b ls | grep -c '^done')" "0" "ls hides done by default"
ok "$(b ls --all | grep -c '^done')" "1" "ls --all shows done"
ok "$(b ls --all | grep ' 1.1 ' | awk '{print $1, $2}')" "done 0d" "ls prints the status and the days"
ok "$(b find FIRST item | awk '{print $4}')" "1.1" "find matches words in the title"
b add t b 3.1 --title z --rows x/plan.md#a --jira K-9 > /dev/null
b mv 3.1 in-review --pr https://github.com/o/r/pull/12 > /dev/null; b mv 3.1 in-review --pr https://github.com/o/r/pull/12 > /dev/null
ok "$(f 3.1 pr)" "https://github.com/o/r/pull/12" "mv --pr records the url once"
b add t ABC-9 --title 'the ticket summary' --jira ABC-9 > /dev/null
ok "$(q "select block from item where id = 'ABC-9'")|$(q "select count(*) from block where id = 'ABC-9'")" "|0" "add with no block puts a ticket on its topic"
b mv t/ABC-9 in-progress > /dev/null; ok "$(f ABC-9 status)" "in progress" "a ticket on its topic moves and shows"
f ABC-9 since > "$T/since"
b log ABC-9 'review posted' --owner dev > /dev/null; ok $? 0 "log exits 0"
ok "$(b show ABC-9 | tail -1 | sed 's/^- [0-9-]* [0-9:]* //')" "in progress (dev): review posted" "log appends one line with the current status and the note"
ok "$(f ABC-9 status); $(f ABC-9 since | cmp -s - "$T/since" && echo same)" "in progress; same" "log keeps the status and its since"
b log NOPE-1 'x' > /dev/null 2>&1; ok $? 1 "log on an unknown id exits 1"
mkdir -p "$R/artifacts/t/ABC-9/evidence"; touch "$R/artifacts/t/ABC-9/evidence/run.md"
b check > "$T/check" 2>&1; ok $? 0 "a ticket on its topic with run files passes check"
mkdir -p "$R/artifacts/t/stray"; b check > "$T/check" 2>&1; ok "$?:$(grep -c '^warn t/stray: a folder under a topic with no block or item row' "$T/check")" "0:1" "a topic folder with no row only warns: a topic's shared artifacts sit there"; rmdir "$R/artifacts/t/stray"
mkdir -p "$R/artifacts/t/b/stray"; b check > "$T/check" 2>&1; ok "$?:$(grep -c '^warn t/b/stray: a folder under a block with no item row' "$T/check")" "0:1" "a block folder with no item row only warns"; rmdir "$R/artifacts/t/b/stray"
mkdir -p "$R/nowhere"; b check > "$T/check" 2>&1; ok "$?:$(grep -c '^nowhere: the board root holds only board.db, .jira-site and artifacts/' "$T/check")" "1:1" "a root folder other than artifacts/ fails check"; rmdir "$R/nowhere"
mkdir -p "$R/artifacts/t/evidence" "$R/artifacts/t/b/evidence" "$R/artifacts/t/ABC-9/work"; b check > "$T/check" 2>&1; ok "$?:$(grep -c '^warn' "$T/check")" "0:0" "shared evidence/ in a topic or block and any folder in an item pass check"
for d in t/artifacts t/b/artifacts t/ABC-9/artifacts; do mkdir -p "$R/artifacts/$d"; b check > "$T/check" 2>&1; ok "$?:$(grep -c "^$d: an artifacts/ folder inside artifacts/" "$T/check")" "1:1" "a nested $d folder fails check"; rmdir "$R/artifacts/$d"; done
mkdir -p "$R/artifacts/nope"; b check > "$T/check" 2>&1; ok "$?:$(grep -c '^nope: a folder with no topic row' "$T/check")" "1:1" "a folder under artifacts/ with no topic row fails check"; rmdir "$R/artifacts/nope"
b add t artifacts --title x > /dev/null 2>&1; ok $? 1 "a reserved name is refused as an id"
b add t b P-1 --title p --evidence ../../../../t.prompt.md > /dev/null; b check > "$T/check" 2>&1; ok $? 1 "an evidence: path to a parked prompt fails check"; q "delete from item where id = 'P-1'"
b add t b P-2 --title p --evidence ../../../../t.prompt.md#x > /dev/null; b check > "$T/check" 2>&1; ok $? 1 "a parked prompt with an anchor fails check too"; q "delete from item where id = 'P-2'"
b add t ABC-9 X --title x > /dev/null 2>&1; ok $? 1 "a block cannot be added inside a ticket item"
b add t b --title x > /dev/null 2>&1; ok $? 1 "a ticket cannot be added over a block"
b add _status x --title x > /dev/null 2>&1; ok $? 1 "a reserved topic name is refused"
b add t b D-2 --title d --kind defect --fixes NOPE > /dev/null; ok "$(b check 2>&1 | grep -c '^warn .*fixes NOPE')" "1" "a fixes target off the board warns"; q "delete from item where id = 'D-2'"

b add t e E-1 --title e > /dev/null; mkdir -p "$R/artifacts/t/e/E-1/evidence"; touch "$R/artifacts/t/e/E-1/evidence/run.md"
b mv E-1 done > /dev/null 2>&1; ok $? 0 "done with a file in evidence/ is accepted"
touch "$R/artifacts/t/e/proof.md"; b add t e E-2 --title e --evidence ../proof.md > /dev/null
b mv E-2 done > /dev/null 2>&1; ok $? 0 "done with an evidence: path that exists is accepted"
b add t e E-3 --title e --evidence ../missing.md > /dev/null
b mv E-3 done > /dev/null 2>&1; ok $? 1 "done with an evidence: path that is missing is refused"
touch "$T/t.prompt.md"; b add t e E-4 --title e --evidence ../../../../t.prompt.md > /dev/null
b mv E-4 done > /dev/null 2>&1; ok $? 1 "done with a parked prompt as its evidence is refused"
b add t e E-5 --title e --status done > /dev/null 2>&1; ok $? 1 "add straight to done with no evidence is refused"
ok "$(q "select count(*) from item where id = 'E-5'")" "0" "a refused add leaves no row behind"
b add t e E-6 --title e --status done --evidence ../proof.md > /dev/null 2>&1; ok $? 0 "add straight to done with an evidence: path is accepted"
b mv E-3 done --reason "wont do" > /dev/null 2>&1; ok $? 0 "done with a reason needs no evidence"
ok "$(f E-3 status)/$(f E-3 reason)" "done/wont do" "the reason is stored"
ok "$(b show E-3 | tail -1 | grep -c 'done/wont do')" "1" "the log line carries the reason"
ok "$(b ls t | grep -c ' E-3 ')" "0" "a reasoned done is hidden like any done"
ok "$(b ls t --all | grep ' E-3 ' | awk '{print $1}')" "done/wont-do" "ls prints the status and its reason as one word"
b add t e E-16 --title e --status done --reason duplicate > /dev/null 2>&1; ok $? 0 "add straight to done with a reason needs no evidence"
b add t e E-17 --title e --status todo --reason specified > /dev/null; ok "$(f E-17 status)/$(f E-17 reason)" "todo/specified" "add at todo takes the specified reason"
b mv E-17 "on hold" --reason parked --note 'parked by the user' > /dev/null; ok "$(f E-17 status)/$(f E-17 reason)" "on hold/parked" "on hold takes its reasons"
b mv E-17 in-review --reason wont-do > /dev/null 2>&1; ok $? 1 "a reason of done is refused on in review"
b add t e E-7 --title e > /dev/null; b mv E-7 done --evidence ../proof.md > /dev/null 2>&1; ok $? 0 "done with --evidence naming a file that exists is accepted"
ok "$(f E-7 evidence)" "../proof.md" "mv --evidence records the path"
b add t e E-8 --title e > /dev/null; b show E-8 > "$T/before8"; b mv E-8 done --evidence ../missing.md > /dev/null 2>&1; ok $? 1 "done with --evidence naming a missing file is refused"
ok "$(b show E-8 | cmp -s - "$T/before8" && echo same)" "same" "a refused --evidence leaves the item alone"
b add t e E-9 --title e --evidence . > /dev/null; b mv E-9 done > /dev/null 2>&1; ok $? 1 "an evidence: path naming the item's own folder is refused"
mkdir -p "$R/artifacts/t/e/empty"; b add t e E-10 --title e --evidence ../empty > /dev/null; b mv E-10 done > /dev/null 2>&1; ok $? 1 "an evidence: path naming an empty folder is refused"
mkdir -p "$R/artifacts/t/e/area"; touch "$R/artifacts/t/e/area/run.md"; b add t e E-11 --title e --evidence ../area > /dev/null; b mv E-11 done > /dev/null 2>&1; ok $? 0 "an evidence: path naming a folder that holds a file is accepted"
b add t e E-12 --title e > /dev/null; mkdir -p "$R/artifacts/t/e/E-12/evidence/sub"; touch "$R/artifacts/t/e/E-12/evidence/.DS_Store"; b mv E-12 done > /dev/null 2>&1; ok $? 1 "evidence/ holding only an empty folder and a dot file is refused"
touch "$R/artifacts/t/e/E-12/evidence/sub/run.log"; b mv E-12 done > /dev/null 2>&1; ok $? 0 "a file in a folder under evidence/ is accepted"
b add t e E-14 --title e > /dev/null; mkdir -p "$R/artifacts/t/e/E-14"; b add t e E-13 --title e --evidence ../E-14 > /dev/null; b mv E-13 done > /dev/null 2>&1; ok $? 1 "another item's empty folder is refused"
rm -r "$R/artifacts/t/e"; b rm t > /dev/null; rm -r "$R/artifacts/t"; b add t b 1.1 --title 'first item' > /dev/null

b add t a A-1 --title a --status in-review --owner o > /dev/null
ok "$(b ls t | grep ' A-1 ' | awk '{print $2}')" "0d" "ls shows 0d for an item moved today"
q "update item set since = '$(date -v-3d '+%Y-%m-%d %H:%M')' where id = 'A-1'"
ok "$(b ls t | grep ' A-1 ' | awk '{print $2}')" "3d" "ls shows the days an item has spent in its status"
b add t a A-2 --title a --status in-review --owner o > /dev/null
mkdir -p "$R/artifacts/t/a"; touch "$R/artifacts/t/a/proof.md"; b add t a A-3 --title a --status done --evidence ../proof.md > /dev/null
q "update item set since = '$(date -v-9d '+%Y-%m-%d %H:%M')' where id = 'A-3'"
b add t a A-7 --title a --status on-hold --reason blocked --owner o > /dev/null
q "update item set since = '$(date -v-5d '+%Y-%m-%d %H:%M')' where id = 'A-7'"
ok "$(b ls --stale 3 | awk '{print $4}' | tr '\n' ' ')" "A-1 A-7 " "ls --stale 3 lists the open items 3 days or more in their status, done left out"
ok "$(b ls --stale 4 | awk '{print $4}' | tr '\n' ' ')" "A-7 " "ls --stale 4 lists only the older one"
CLAUDE_CODE_SESSION_ID=s-1 uv run "$B" --root "$R" mv A-2 in-review --reason testing > /dev/null
ok "$(f A-2 owner)" "s-1" "a move with no --owner takes the session id"
ok "$(b show A-2 | grep -c '^- .* in review/testing (s-1)')" "1" "the log line names the session id"
CLAUDE_CODE_SESSION_ID=s-1 uv run "$B" --root "$R" mv A-2 in-review --owner x > /dev/null
ok "$(f A-2 owner)" "x" "--owner wins over the session id"
b mv A-2 in-review --reason testing > /dev/null
ok "$(f A-2 owner)" "x" "a move with neither keeps the owner"
CLAUDE_CODE_SESSION_ID=s-2 uv run "$B" --root "$R" land f00d A-2 > /dev/null
ok "$(f A-2 owner)" "x" "land keeps the owner"
CLAUDE_CODE_SESSION_ID=s-3 uv run "$B" --root "$R" add t a A-4 --title a --status in-progress > /dev/null
ok "$(f A-4 owner)" "s-3" "add straight to in progress takes the session id"
CLAUDE_CODE_SESSION_ID=s-3 uv run "$B" --root "$R" add t a A-5 --title a > /dev/null
ok "$(f A-5 owner)" "" "add at todo sets no owner"
b add t a A-6 --title a --status in-review --owner o > /dev/null; q "update item set since = '' where id = 'A-6'"
ok "$(b ls --stale 4 | grep -c ' A-6 ')" "1" "ls --stale lists an open item whose since holds no date"
b rm t > /dev/null; rm -r "$R/artifacts/t"; b add t b 1.1 --title 'first item' > /dev/null

mkdir -p "$T/bin"; cat > "$T/bin/gh" <<'EOF2'
#!/bin/sh
case "$3" in
  */21) echo '{"mergeCommit":{"oid":"aaa"},"mergedAt":"2026-10-20T10:00:00Z","state":"MERGED"}' ;;
  */22) echo '{"mergeCommit":{"oid":"bbb"},"mergedAt":"2026-10-21T10:00:00Z","state":"MERGED"}' ;;
  */23) echo '{"mergeCommit":null,"mergedAt":null,"state":"CLOSED"}' ;;
  */24) echo '{"mergeCommit":null,"mergedAt":null,"state":"OPEN"}' ;;
  */26) echo '{"mergeCommit":{"oid":"ccc"},"mergedAt":"2026-10-19T10:00:00Z","state":"MERGED"}' ;;
  */27) uv run "$BOARD_PY" --root "$BOARD_ROOT" mv M-7 in-review --owner o --pr https://github.com/o/r/pull/24 > /dev/null
        echo '{"mergeCommit":{"oid":"ddd"},"mergedAt":"2026-10-22T10:00:00Z","state":"MERGED"}' ;;
  *) echo 'GraphQL: Could not resolve to a PullRequest' >&2; exit 1 ;;
esac
EOF2
chmod +x "$T/bin/gh"; U=https://github.com/o/r/pull
b add t m M-1 --title m --status in-review --owner o --pr $U/21 > /dev/null; b mv M-1 in-review --owner o --pr $U/22 > /dev/null; b mv M-1 in-review --owner o --pr $U/26 > /dev/null
b add t m M-2 --title m --status in-review --owner o --pr $U/23 > /dev/null
b add t m M-3 --title m --status in-review --owner o --pr $U/21 > /dev/null; b mv M-3 in-review --owner o --pr $U/24 > /dev/null
b add t m M-4 --title m --status in-review --reason testing --owner o --pr $U/21 > /dev/null
b add t m M-5 --title m --status in-review --owner o > /dev/null
b add t m M-6 --title m --status in-review --owner o --pr $U/25 > /dev/null
b add t m M-7 --title m --status in-review --owner o --pr $U/27 > /dev/null
b add t m M-8 --title m --status in-review --owner o --pr $U/22 > /dev/null; mkdir -p "$R/artifacts/t/m/M-8/evidence"; echo pass > "$R/artifacts/t/m/M-8/evidence/run.md"
echo pass > "$R/ext.md"; b add t m M-9 --title m --status in-review --owner o --pr $U/22 --evidence ../../../../ext.md > /dev/null
CLAUDE_CODE_SESSION_ID=s-9 BOARD_PY="$B" BOARD_ROOT="$R" PATH="$T/bin:$PATH" uv run "$B" --root "$R" prs > "$T/prs" 2>&1; ok $? 0 "prs exits 0 when one PR cannot be read"
ok "$(f M-1 status)/$(f M-1 reason)/$(f M-1 landed)" "in review/testing/bbb" "an item whose PRs all merged lands on the merge commit of the PR merged last"
ok "$(f M-1 owner)" "o" "prs keeps the owner"
ok "$(f M-2 status)/$(f M-2 reason)" "in review/" "a PR closed unmerged leaves the item waiting"
ok "$(grep -c 'M-2.*pull/23' "$T/prs")" "1" "prs names the item and its closed PR"
ok "$(f M-3 reason)" "" "an open PR leaves the item waiting"
ok "$(grep -c 'M-3' "$T/prs")" "0" "an item still waiting on review is not printed"
ok "$(f M-4 landed)" "" "an item already testing is untouched"
ok "$(f M-5 reason)" "" "an item with no PR is untouched"
ok "$(f M-6 reason)" "" "an item whose PR cannot be read is untouched"
ok "$(grep -c '^warn .*M-6' "$T/prs")" "1" "prs warns about a PR it cannot read"
ok "$(f M-7 reason)" "" "a PR added while prs reads gh keeps the item waiting"
ok "$(f M-8 status)/$(f M-8 reason)/$(f M-8 landed)/$(f M-8 owner)" "done//bbb/o" "an item whose PRs all merged and whose evidence/ holds proof goes to done"
ok "$(grep -c 'M-8.*done' "$T/prs")" "1" "prs names the item it moved to done"
ok "$(f M-9 status)" "done" "an item whose proof is an evidence: path goes to done"
b rm t > /dev/null; rm -rf "$R/artifacts/t" "$R/ext.md"

W=$T/ws; WR=$W/.workspace/board; wb() { uv run "$B" --root "$WR" "$@"; }
wb add t b H-1 --title 'a </script> title' --status in-progress --owner o --note 'first move' > /dev/null
ok "$([ -f "$W/board.html" ] && echo made)" "made" "a write on a board under .workspace writes board.html at the workspace root"
W0=$T/ws0; mkdir -p "$W0/.workspace/board"; uv run "$B" --root "$W0/.workspace/board" view
ok "$([ -e "$T/board.html" ] || [ -e "$R/board.html" ] && echo made || echo none)" "none" "a board outside .workspace gets no board.html"
uv run python - "$W/board.html" <<'EOF2'; ok $? 0 "board.html embeds the rows and the statuses as JSON, a </script> title escaped, and loads no script from the network"
import json, re, sys
html = open(sys.argv[1]).read()
d = json.loads(re.search(r'<script id="board-data" type="application/json">(.*?)</script>', html, re.S).group(1))
i = d["items"][0]
ok = len(d["items"]) == 1 and i["title"] == "a </script> title" and i["path"] == "t/b/H-1" and i["status"] == "in progress" and any("first move" in l for l in i["log"])
ok = ok and d["statuses"][0] == "todo" and "in progress" in d["open"] and d["root"].endswith("/.workspace/board")
ok = ok and "__BOARD_" not in html and 'src="http' not in html
sys.exit(0 if ok else 1)
EOF2
ok "$(grep -c '"items": \[\]' "$W0/board.html")" "1" "view on a board with no database embeds an empty row list"
ok "$(wb url t)" "file://$W/board.html?topic=t" "url prints board.html filtered to a topic"
ok "$(wb url t --q 'a b' --defects --closed)" "file://$W/board.html?topic=t&q=a+b&defects=1&closed=1" "url carries the search and both switches"
ok "$(wb url)" "file://$W/board.html" "url with no filter prints the bare page"
wb url nope > /dev/null 2>&1; ok $? 1 "url refuses a topic with no item"
b url > /dev/null 2>&1; ok $? 1 "url refuses a board outside .workspace"

b add t b R-1 --title r > /dev/null; mkdir -p "$R/artifacts/t/b/R-1/evidence"
ok "$(b rm t | grep -c "t: rows deleted; its folder $R/artifacts/t is left")" "1" "rm names the folder it leaves"
ok "$(q "select count(*) from item where topic = 't'")/$(q "select count(*) from topic where id = 't'")/$(q "select count(*) from log where topic = 't'")" "0/0/0" "rm deletes the topic's items, blocks, logs and topic"
b rm nope > /dev/null 2>&1; ok $? 1 "rm on an unknown topic exits 1"

P=$T/big; for n in 1 2 3; do uv run "$B" --root "$P" add t b "$n" --title "item $n" > /dev/null; done
for n in 1 2 3; do (for i in $(seq 1 100); do uv run "$B" --root "$P" mv "$n" in-progress --owner w --note "w$n-$i" > /dev/null 2>> "$T/par.err"; done) & done; wait
ok "$(wc -c < "$T/par.err" | tr -d ' ')" "0" "moves from parallel processes raise no error"
ok "$(sqlite3 "$P/board.db" "select count(*) from log where note like 'w%'")" "300" "moves from parallel processes keep every log row"
rm -rf "$T"; exit $fail
