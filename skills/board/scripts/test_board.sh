#!/bin/sh
# Drives board.py on a temp board.db through add, mv, log, land, prs, view, json, check and rm; prints FAIL lines and exits 1 on any.
B=${B:-$(cd "$(dirname "$0")" && pwd)/board.py}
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
b show 1.1 > "$T/before"; grep -v "^files:" "$T/before" > "$T/before.nofiles"; b mv 1.1 done > /dev/null 2>&1; ok $? 1 "done with no evidence is refused"
ok "$(b mv 1.1 done 2>&1 | grep -c '^1.1: done needs its proof')" "1" "the refusal names the item"
ok "$(b show 1.1 | cmp -s - "$T/before" && echo same)" "same" "a refused done leaves the item alone"
mkdir -p "$R/artifacts/t/b/1.1/evidence"; b mv 1.1 done > /dev/null 2>&1; ok $? 1 "done with an empty evidence/ is refused"
ok "$(b mv 1.1 dropped 2>&1 | grep -c 'not a status; one of todo, on hold, in progress, in review, done')" "1" "a retired status is refused naming the statuses"
ok "$(b mv 1.1 done --reason nonsense 2>&1 | grep -c 'not a reason of done; none or wont do, duplicate, spec, known')" "1" "a reason outside the list is refused naming the list"
b mv 1.1 on-hold --reason testing > /dev/null 2>&1; ok $? 1 "a reason of another status is refused"
ok "$(b show 1.1 | grep -v "^files:" | cmp -s - "$T/before.nofiles" && echo same)" "same" "a refused status or reason leaves the item alone"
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
b add t b S-1 --title 'no files yet' > /dev/null
ok "$(cd "$T" && b show S-1 | grep '^folder:\|^files:')" "folder: board/artifacts/t/b/S-1
files: none, the folder is made when the first file lands" "show names an item folder not made yet, relative to the cwd"
ok "$([ -d "$R/artifacts/t/b/S-1" ] && echo made)" "" "show makes no folder"
mkdir -p "$R/artifacts/t/b/S-1/evidence/shots-1"; touch "$R/artifacts/t/b/S-1/notes.md" "$R/artifacts/t/b/S-1/evidence/run.md"
ok "$(b show S-1 | grep '^files:')" "files: evidence/ evidence/run.md evidence/shots-1/ notes.md" "show lists the folder and evidence/ one level deep"
sqlite3 "$R/board.db" "update topic set title = 'Topic T', docs = 'docs/t', jira = 'K-1' where id = 't'"
ok "$(b topic t | tr '\n' '|')" "id: t|title: Topic T|docs: docs/t|jira: K-1|block: b (b) b|" "topic prints the topic's fields and its blocks"
b topic nope > /dev/null 2>&1; ok $? 1 "topic on an unknown topic exits 1"
b json | uv run python -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if len(d)==5 and d[0]["topic"]=="t" and d[0]["path"]=="t/b/1.1" and d[0]["log"][0].endswith("todo: added") else 1)'; ok $? 0 "json parses with every item, its path and its log"
b add t b fix/DPT-1-x --title 'a branch-name id' > /dev/null
ok "$(b show fix/DPT-1-x | grep '^title:')" "title: a branch-name id" "an id holding a slash resolves whole"
b rename fix/DPT-1-x fix/DPT-2-x > /dev/null; ok "$(b show fix/DPT-2-x | grep '^title:')" "title: a branch-name id" "rename takes an id holding a slash"
mkdir -p "$R/artifacts/t/b/fix/DPT-2-x/evidence"; b rename fix/DPT-2-x feat/DPT-3-x > /dev/null 2>&1; ok $? 0 "rename of a slash id moves its folder"
ok "$(test -d "$R/artifacts/t/b/feat/DPT-3-x/evidence" && echo moved)" "moved" "the folder lands under the block at the new id"
ok "$(test -d "$R/artifacts/t/b/fix" && echo left)" "" "rename removes the parent a slash id leaves empty"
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
(cd "$T" && b add t e E-18 --title e > /dev/null && b mv E-18 done --evidence board/artifacts/t/e/proof.md > /dev/null 2>&1); ok $? 0 "done with --evidence relative to the cwd is accepted"
ok "$(f E-18 evidence)" "../proof.md" "a cwd-relative --evidence is stored relative to the item folder"
(cd "$T" && b add t e E-19 --title e --evidence board/artifacts/t/e/area#x > /dev/null); ok "$(f E-19 evidence)" "../area#x" "add stores a cwd-relative --evidence relative to the item folder, its anchor kept"
W2="$T/w/.workspace/board"; mkdir -p "$T/c2/evidence"; touch "$T/c2/evidence/run.md"; (cd "$T/c2" && uv run "$B" --root "$W2" add t e E-20 --title e --evidence evidence/run.md > /dev/null); ok "$(uv run "$B" --root "$W2" show E-20 | sed -n 's/^evidence: //p')" "evidence/run.md" "a path outside the workspace is never rewritten, so an item path not made yet stays"
mkdir -p "$T/real/a/b/ws" "$T/L"; ln -s "$T/real/a/b/ws" "$T/L/ws"; LR="$T/L/ws/.workspace/board"
mkdir -p "$T/L/other"; touch "$T/L/other/proof.md"; uv run "$B" --root "$LR" add t e S-2 --title s > /dev/null; (cd "$T/L" && uv run "$B" --root "$LR" mv S-2 done --evidence other/proof.md > /dev/null 2>&1); ok $? 1 "a target outside a symlinked workspace is not rewritten into a path that misses"
uv run "$B" --root "$LR" add t e S-1 --title s > /dev/null; mkdir -p "$LR/artifacts/t/e"; touch "$LR/artifacts/t/e/proof.md"
(cd "$T/L/ws" && uv run "$B" --root "$LR" mv S-1 done --evidence .workspace/board/artifacts/t/e/proof.md > /dev/null 2>&1); ok $? 0 "a cwd-relative --evidence under a symlinked root is accepted"
ok "$(uv run "$B" --root "$LR" show S-1 | sed -n 's/^evidence: //p')" "../proof.md" "and stored relative to the item folder"
mkdir -p "$T/w3/.workspace" "$T/w3/docs" "$T/s3/x/y/board"; ln -s "$T/s3/x/y/board" "$T/w3/.workspace/board"; touch "$T/w3/docs/plan.md"; BR="$T/w3/.workspace/board"
uv run "$B" --root "$BR" add t e L-1 --title l > /dev/null; (cd "$T/w3" && uv run "$B" --root "$BR" mv L-1 done --evidence docs/plan.md > /dev/null 2>&1); ok $? 0 "a cwd-relative --evidence under a symlinked board folder is accepted"
mkdir -p "$BR/artifacts/t/e"; touch "$BR/artifacts/t/e/run.md"; uv run "$B" --root "$BR" add t e L-2 --title l > /dev/null; (cd "$T/w3" && uv run "$B" --root "$BR" mv L-2 done --evidence .workspace/board/artifacts/t/e/run.md > /dev/null 2>&1); ok "$?:$(uv run "$B" --root "$BR" show L-2 | sed -n 's/^evidence: //p')" "0:../run.md" "a target inside a symlinked board folder is stored relative to the item folder"
mkdir -p "$T/w4/.workspace" "$T/w4/docs" "$T/w4/w4/docs" "$T/d4/board"; ln -s "$T/d4/board" "$T/w4/.workspace/board"; echo t > "$T/w4/docs/plan.md"; echo decoy > "$T/w4/w4/docs/plan.md"; BD="$T/w4/.workspace/board"
uv run "$B" --root "$BD" add t e X-1 --title x > /dev/null; (cd "$T/w4" && uv run "$B" --root "$BD" mv X-1 done --evidence docs/plan.md > /dev/null 2>&1)
X=$(uv run "$B" --root "$BD" show X-1 | sed -n 's/^evidence: //p'); ok "$(cd "$BD/artifacts/t/e" 2>/dev/null; cat "$(uv run python -c 'import os,sys; print(os.path.normpath(os.path.join(sys.argv[1], sys.argv[2])))' "$BD/artifacts/t/e/X-1" "$X")")" "t" "a rewrite never lands on a same-named decoy file"
mkdir -p "$T/w5/.workspace" "$T/w5/a/b" "$T/w5/a/docs" "$T/w5/docs" "$T/d5/board"; ln -s "$T/d5/board" "$T/w5/.workspace/board"; ln -s "$T/w5/a/b" "$T/w5/lnk"; echo real > "$T/w5/a/docs/plan.md"; echo decoy > "$T/w5/docs/plan.md"; BY="$T/w5/.workspace/board"
uv run "$B" --root "$BY" add t e Y-1 --title y > /dev/null; (cd "$T/w5" && uv run "$B" --root "$BY" mv Y-1 done --evidence lnk/../docs/plan.md > /dev/null 2>&1)
Y=$(uv run "$B" --root "$BY" show Y-1 | sed -n 's/^evidence: //p'); ok "$(uv run python -c 'import os,sys; p=os.path.normpath(os.path.join(sys.argv[1], sys.argv[2])); print(open(p).read().strip() if os.path.exists(p) else "unresolved")' "$BY/artifacts/t/e/Y-1" "$Y")" "$( [ -z "$Y" ] && echo unresolved || echo real)" "a path through a symlink and .. is never bound to a decoy"
(cd "$T/w5" && uv run "$B" --root "$BY" add t e Y-2 --title y --evidence a/docs/plan.md > /dev/null); ok "$(uv run "$B" --root "$BY" show Y-2 | sed -n 's/^evidence: //p' | grep -c 'private\|var/folders\|tmp')" "0" "a rewrite under a symlinked board never names the machine's own folders"
mkdir -p "$T/w6/.workspace/board" "$T/w6/docs" "$T/w6/source/repo"; echo x > "$T/w6/docs/x.md"; B6="$T/w6/.workspace/board"; uv run "$B" --root "$B6" add t e U-1 --title u > /dev/null
(cd "$T/w6/source/repo" && uv run "$B" --root "$B6" mv U-1 done --evidence ../../docs/x.md > /dev/null 2>&1); ok "$?:$(uv run "$B" --root "$B6" show U-1 | sed -n 's/^evidence: //p')" "0:../../../../../../docs/x.md" "a cwd-relative path that climbs with .. is rewritten too"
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
mkdir -p "$WR/artifacts/t/b/H-1"; ln -s "$W/gone" "$WR/artifacts/t/b/H-1/dangling"; wb view > /dev/null 2>&1; ok $? 0 "a dangling link in an item folder leaves the page build alone"; rm "$WR/artifacts/t/b/H-1/dangling"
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
det() { # the item's files as board.html lists them, one "E|A <path>" line per file, evidence first
  uv run python -c 'import json, re, sys
d = json.loads(re.search(r"<script id=\"board-data\" type=\"application/json\">(.*?)</script>", open(sys.argv[1]).read(), re.S).group(1))
det = next(i for i in d["items"] if i["id"] == sys.argv[2])["detail"]
far = d["linked"].get(det.get("linked"), [{}, 0])[0]
for tag, groups in (("E", det.get("evidence", {})), ("E", far), ("A", det.get("artifacts", {}))):
    for folder, fs in groups.items():
        for name, _ in fs: print(tag, (folder + "/" if folder else "") + name)
print("more", *det.get("more", [0, 0]))' "$W/board.html" "$1"; }
HD=$WR/artifacts/t/b/H-1; echo secret > "$HD/locked.md"; chmod 000 "$HD/locked.md"; mkfifo "$HD/pipe"
( wb view > /dev/null 2>&1; echo $? > "$T/view-rc" ) & vp=$!; sleep 5; kill $vp 2> /dev/null
ok "$(cat "$T/view-rc" 2> /dev/null)" "0" "an unreadable file and a FIFO in an item folder leave the page build alone"
ok "$(det H-1 | grep -c '^A locked.md')$(det H-1 | grep -c pipe)" "10" "an unreadable file is listed by its name, a FIFO is not listed"
chmod 600 "$HD/locked.md"; rm "$HD/locked.md" "$HD/pipe"
mkdir -p "$HD/bulk" "$HD/evidence"; for i in $(seq 1 101); do : > "$HD/bulk/f$i.txt"; done; echo proof > "$HD/evidence/run.md"; wb view > /dev/null 2>&1
ok "$(det H-1 | grep -c '^E evidence/run.md')$(det H-1 | grep -c '^[EA] ') $(det H-1 | grep '^more')" "1100 more 0 2" "evidence stays listed when the item folder holds more than the listed files, and the unlisted rest is counted as artifacts"
rm -r "$HD/bulk" "$HD/evidence"; mkdir -p "$WR/artifacts/t/b/H-2" "$W/proof"; echo p > "$W/proof/run.md"; echo card > "$W/t.prompt.md"; echo d > "$HD/draft-notes.md"
wb add t b H-2 --title sibling --status in-progress --owner o > /dev/null; echo s > "$WR/artifacts/t/b/H-2/s.md"
wb mv H-1 in-progress --evidence "../../../../../../proof/run.md#case-1" > /dev/null; ok "$(det H-1 | grep -c '^E proof/run.md$')" "1" "an evidence path with an anchor lists its file as evidence"
wb mv H-1 in-progress --evidence "../../../../../../t.prompt.md" > /dev/null; ok "$(det H-1 | grep -c 'prompt')" "0" "a park card named as the evidence path is not shown as evidence"
wb mv H-1 in-progress --evidence ".." > /dev/null; ok "$(det H-1 | grep -c '^E')$(det H-1 | grep -c 's.md')" "00" "an evidence path above the item folder lists no sibling's files"
ok "$(det H-1 | grep -c draft)" "0" "a draft-named file is never listed"
ok "$(ls -A "$W/.workspace" | tr '\n' ',')" "board," "a board write generates nothing under .workspace/ but the board itself"
rm -r "$WR/artifacts/t/b/H-2" "$W/proof" "$W/t.prompt.md" "$HD/draft-notes.md"
ok "$(grep -c '"items": *\[\]' "$W0/board.html")" "1" "view on a board with no database embeds an empty row list"
ok "$(wb url t)" "file://$W/board.html?topic=t" "url prints board.html filtered to a topic"
ok "$(wb url t --q 'a b' --defects --closed)" "file://$W/board.html?topic=t&q=a+b&defects=1&closed=1" "url carries the search and both switches"
ok "$(wb url)" "file://$W/board.html" "url with no filter prints the bare page"
wb url nope > /dev/null 2>&1; ok $? 1 "url refuses a topic with no item"
b url > /dev/null 2>&1; ok $? 1 "url refuses a board outside .workspace"

b add t b R-1 --title r > /dev/null; mkdir -p "$R/artifacts/t/b/R-1/evidence"
ok "$(b rm t | grep -c "t: rows deleted; its folder $R/artifacts/t is left")" "1" "rm names the folder it leaves"
ok "$(q "select count(*) from item where topic = 't'")/$(q "select count(*) from topic where id = 't'")/$(q "select count(*) from log where topic = 't'")" "0/0/0" "rm deletes the topic's items, blocks, logs and topic"
b rm nope > /dev/null 2>&1; ok $? 1 "rm on an unknown topic exits 1"

S=$T/ws2/.workspace/board; A=$S/artifacts; s() { uv run "$B" --root "$S" "$@"; }; sq() { sqlite3 "$S/board.db" "$1"; }
s add z b I-1 --title i > /dev/null; mkdir -p "$A/z/b/I-1/evidence"; touch "$A/z/b/I-1/evidence/a.png"
mkdir -p "$A/z/b/I-1/gsi/.terraform/providers"; touch "$A/z/b/I-1/gsi/.terraform/providers/p"
s check > "$T/check" 2>&1; ok "$?:$(grep -c '^z/b/I-1/gsi/.terraform: a cache folder' "$T/check")" "1:1" "a .terraform folder in an item fails check, naming it"
rm -r "$A/z/b/I-1/gsi"; mkdir -p "$A/z/b/I-1/evidence/prof/Default/Code Cache"; touch "$A/z/b/I-1/evidence/prof/Default/Code Cache/x"
s check > "$T/check" 2>&1; ok "$?:$(grep -c 'Code Cache: a cache folder' "$T/check")" "1:1" "a browser profile cache in evidence/ fails check"
rm -r "$A/z/b/I-1/evidence/prof"; s check > /dev/null 2>&1; ok $? 0 "the board passes check once the cache folder is gone"
truncate -s 20M "$A/z/b/I-1/evidence/at.bin"; s check > "$T/check" 2>&1
ok "$?:$(grep -c 'at.bin' "$T/check")" "0:0" "a file of exactly 20 MB passes check with no warning"
truncate -s 20971521 "$A/z/b/I-1/evidence/over.bin"; s check > "$T/check" 2>&1
ok "$?:$(grep -c '^warn z/b/I-1/evidence/over.bin: 20 MB, over the 20 MB' "$T/check")" "0:1" "a file over 20 MB warns, naming it, and check still passes"
rm "$A/z/b/I-1/evidence/"*.bin; for n in 1 2 3 4 5 6 7 8 9 10; do truncate -s 20M "$A/z/b/I-1/evidence/p$n.bin"; done
s check > "$T/check" 2>&1; ok "$(grep -c 'z/b/I-1: ' "$T/check")" "0" "an item folder of exactly 200 MB has no size warning"
truncate -s 1M "$A/z/b/I-1/evidence/p11.bin"; s check > "$T/check" 2>&1
ok "$(grep -c '^warn z/b/I-1: 201 MB, over the 200 MB' "$T/check")" "1" "an item folder over 200 MB warns, naming it"
rm "$A/z/b/I-1/evidence/"p*.bin; mkdir -p "$A/z/b/evidence"; for n in 1 2 3 4 5 6 7 8 9 10 11; do truncate -s 19M "$A/z/b/evidence/s$n.bin"; done
s check > "$T/check" 2>&1; ok "$(grep -c '^warn z/b: 209 MB, over the 200 MB' "$T/check")" "1" "a block's shared folder over 200 MB warns"
rm -r "$A/z/b/evidence"

old=$(date -v-60d '+%Y-%m-%d %H:%M' 2>/dev/null || date -d '60 days ago' '+%Y-%m-%d %H:%M')
young=$(date -v-59d '+%Y-%m-%d %H:%M' 2>/dev/null || date -d '59 days ago' '+%Y-%m-%d %H:%M')
text() { mkdir -p "$(dirname "$1")"; yes "a line of a captured log $2" | head -c "$3" > "$1"; }
for i in K-old K-young K-open K-c; do s add z c "$i" --title "$i" > /dev/null; done
for i in K-old K-young K-open; do mkdir -p "$A/z/c/$i/evidence"; done
text "$A/z/c/K-old/evidence/run.log" 1 2097152; touch -t 202601020304 "$A/z/c/K-old/evidence/run.log"; cp "$A/z/c/K-old/evidence/run.log" "$T/orig.log"
text "$A/z/c/K-old/evidence/small.log" 2 1048576; text "$A/z/c/K-old/evidence/linked.json" 3 2097152; text "$A/z/c/K-old/evidence/pinned/p.txt" 4 2097152
head -c 2097152 /dev/urandom > "$A/z/c/K-old/evidence/random.bin"; text "$A/z/c/K-old/evidence/shot.png" 5 2097152
text "$A/z/c/K-young/evidence/run.log" 6 2097152; text "$A/z/c/K-open/evidence/run.log" 7 2097152
mkdir -p "$T/ws2/docs/z"; echo "[log](../../.workspace/board/artifacts/z/c/K-old/evidence/linked.json)" > "$T/ws2/docs/z/n.md"
sq "update item set status = 'done', since = '$old', evidence = '' where id in ('K-old', 'K-c'); update item set reason = 'wont do' where id = 'K-c'; update item set status = 'done', since = '$young' where id = 'K-young'"
sq "update item set status = 'in progress', since = '2026-01-01 00:00' where id = 'K-open'; update item set evidence = 'evidence/pinned' where id = 'K-old'"
text "$A/z/c/evidence/shared.log" 8 2097152
s compact --dry-run > "$T/dry"; ok "$(grep -c "would try" "$T/dry"):$(find "$A" -name '*.zst' | wc -l | tr -d ' ')" "2:0" "compact --dry-run lists each file it would try and changes nothing"
s compact > /dev/null; ok $? 0 "compact exits 0"
ok "$([ -f "$A/z/c/K-old/evidence/run.log.zst" ] && [ ! -e "$A/z/c/K-old/evidence/run.log" ] && echo zst)" "zst" "a text file over 1 MB in an item done 60 days ago is replaced by its .zst"
uv run python -c 'import sys; from compression import zstd; sys.exit(0 if zstd.decompress(open(sys.argv[1],"rb").read()) == open(sys.argv[2],"rb").read() else 1)' "$A/z/c/K-old/evidence/run.log.zst" "$T/orig.log"
ok $? 0 "the .zst decompresses to the original bytes"
ok "$(stat -f %Sm -t %Y%m%d%H%M "$A/z/c/K-old/evidence/run.log.zst" 2>/dev/null || date -r "$A/z/c/K-old/evidence/run.log.zst" +%Y%m%d%H%M)" "202601020304" "the .zst keeps the original's modified time"
for f in K-old/evidence/small.log K-old/evidence/linked.json K-old/evidence/pinned/p.txt K-old/evidence/random.bin K-old/evidence/shot.png K-young/evidence/run.log K-open/evidence/run.log evidence/shared.log; do
  ok "$([ -f "$A/z/c/$f" ] && echo kept)" "kept" "compact leaves $f"
done
s mv K-open done > /dev/null; sq "update item set since = '$old' where id = 'K-open'"; sq "update item set since = '$old' where id = 'K-young'"
s compact > /dev/null; ok "$([ -f "$A/z/c/evidence/shared.log.zst" ] && echo zst)" "zst" "a block's shared file is compressed once every item of the block is done 60 days ago"
s check > /dev/null 2>&1; ok $? 0 "a compacted board passes check"
for i in G-1 G-2; do s add z g "$i" --title "$i" > /dev/null; mkdir -p "$A/z/g/$i/evidence"; done
text "$A/z/g/G-1/evidence/pre.log" 9 2097152; echo old > "$A/z/g/G-1/evidence/pre.log.zst"
text "$A/z/g/G-1/evidence/left.log" 10 2097152; echo partial > "$A/z/g/G-1/evidence/left.log.zst.tmp"
text "$A/z/g/G-1/evidence/my log.txt" 11 2097152; echo "[l](../../.workspace/board/artifacts/z/g/G-1/evidence/my%20log.txt)" > "$T/ws2/docs/z/m.md"
text "$A/z/g/G-2/evidence/run.log" 12 2097152
sq "update item set status = 'done', since = '$old' where id = 'G-1'; update item set status = 'done', since = 'unknown' where id = 'G-2'"
s compact --days 0 > "$T/cg" 2>&1; ok $? 0 "compact runs to the end past a .zst.tmp a crashed run left"
ok "$(cat "$A/z/g/G-1/evidence/pre.log.zst"):$([ -f "$A/z/g/G-1/evidence/pre.log" ] && echo kept)" "old:kept" "compact never overwrites an existing <name>.zst"
ok "$([ -f "$A/z/g/G-1/evidence/left.log" ] && echo kept)" "kept" "compact leaves a file whose .zst.tmp a crashed run left"
ok "$([ -f "$A/z/g/G-1/evidence/my log.txt" ] && echo kept)" "kept" "compact leaves a file a doc links with a percent-encoded path"
ok "$([ -f "$A/z/g/G-2/evidence/run.log" ] && echo kept)" "kept" "compact leaves an item whose done date cannot be read, even at --days 0"

# prune: rules from the 2026-11-23 board cleanups in self and alteos
d7=$(date -v-7d '+%Y-%m-%d %H:%M' 2>/dev/null || date -d '7 days ago' '+%Y-%m-%d %H:%M')
d6=$(date -v-6d '+%Y-%m-%d %H:%M' 2>/dev/null || date -d '6 days ago' '+%Y-%m-%d %H:%M')
macho() { mkdir -p "$(dirname "$1")"; printf '\317\372\355\376' > "$1"; dd if=/dev/zero bs=1048576 count="$2" >> "$1" 2>/dev/null; }
for i in P-old P-young P-open P-only P-cut; do s add p a "$i" --title "$i" > /dev/null; done
s add q a Q-1 --title q > /dev/null
for i in P-old P-young P-open P-only P-cut; do mkdir -p "$A/p/a/$i/evidence"; done
echo run > "$A/p/a/P-old/evidence/run.md"; echo png > "$A/p/a/P-old/evidence/shot.png"; mkdir -p "$A/p/a/P-old/evidence/shots"; echo jpg > "$A/p/a/P-old/evidence/shots/a.jpg"
echo png > "$A/p/a/P-old/evidence/linked.png"; mkdir -p "$A/p/a/P-old/evidence/linkdir" "$A/p/a/P-old/evidence/keep"; echo png > "$A/p/a/P-old/evidence/linkdir/x.png"; echo png > "$A/p/a/P-old/evidence/keep/k.png"
macho "$A/p/a/P-old/bin/tool" 21; macho "$A/p/a/P-old/bin/edge" 19; text "$A/p/a/P-old/big.log" 13 22020096
mkdir -p "$A/p/a/P-old/scratch-1/sub"; echo s > "$A/p/a/P-old/scratch-1/sub/note.md"
echo run > "$A/p/a/P-young/evidence/run.md"; echo png > "$A/p/a/P-young/evidence/shot.png"
echo run > "$A/p/a/P-open/evidence/run.md"; echo png > "$A/p/a/P-open/evidence/shot.png"
echo png > "$A/p/a/P-only/evidence/only.png"
echo run > "$A/p/a/P-cut/evidence/run.md"; echo png > "$A/p/a/P-cut/evidence/cut.png"
mkdir -p "$A/q/a/Q-1/evidence"; echo run > "$A/q/a/Q-1/evidence/run.md"
mkdir -p "$T/ws2/docs/p"; printf '[a](../../.workspace/board/artifacts/p/a/P-old/evidence/linked.png)\n[b](../../.workspace/board/artifacts/p/a/P-old/evidence/linkdir/)\n' > "$T/ws2/docs/p/n.md"
sq "update item set status = 'done', since = '$d7', evidence = '' where topic in ('p', 'q') and id <> 'P-open'; update item set since = '$d6' where id = 'P-young'"
sq "update item set status = 'in progress', since = '2026-01-01 00:00' where id = 'P-open'; update item set evidence = 'evidence/keep' where id = 'P-old'"
s add p n scratch-x/y --title nested > /dev/null; mkdir -p "$A/p/n/scratch-x/y/evidence"; echo run > "$A/p/n/scratch-x/y/evidence/run.md"; sq "update item set status = 'done', since = '$d7' where id = 'scratch-x/y'"
for i in P-ghost scratch-9; do s add p a "$i" --title "$i" > /dev/null; mkdir -p "$A/p/a/$i/evidence"; done; s add p scratch-b S-9 --title s > /dev/null; mkdir -p "$A/p/scratch-b/S-9/evidence"
echo png > "$A/p/a/P-ghost/evidence/shot.png"; echo run > "$A/p/a/scratch-9/evidence/run.md"; echo run > "$A/p/scratch-b/S-9/evidence/run.md"
mkdir -p "$A/p/a/P-old/evidence/.prok/scratch" "$A/p/a/P-old/scratch-2"; echo s > "$A/p/a/P-old/evidence/.prok/scratch/state.json"; ln -s /nonexistent-board-target "$A/p/a/P-old/scratch-2/dead"
sq "update item set status = 'done', since = '$d7' where id in ('P-ghost', 'scratch-9', 'S-9'); update item set evidence = 'evidence/gone.md' where id = 'P-ghost'"
ln -s /nonexistent-board-doc.md "$T/ws2/docs/p/dead.md"
s compact --dry-run > /dev/null 2>&1; ok $? 0 "compact runs past a dangling doc link"
H=$T/trash; pr() { BOARD_TRASH="$H" uv run "$B" --root "$S" prune "$@"; }
pr > "$T/pr"; ok $? 0 "prune exits 0"
ok "$(grep '^would move p/' "$T/pr" | sed 's/^would move \([^ ]*\).*/\1/' | sort | tr '\n' ' ')" "p/a/P-cut/evidence/cut.png p/a/P-old/bin/tool p/a/P-old/evidence/shot.png p/a/P-old/evidence/shots/a.jpg p/a/P-old/scratch-1 p/a/P-old/scratch-2 " "prune lists the screenshots, the large binaries and the scratch folders of work done 7 days ago, and keeps the rest"
ok "$(grep -c '^idle topic q$' "$T/pr"):$(grep -c '^idle topic p$' "$T/pr")" "1:0" "prune names a topic whose work is all done 7 days ago with no docs folder, and not a topic with one"
ok "$([ -f "$A/p/a/P-old/evidence/shot.png" ] && [ ! -e "$H" ] && echo same)" "same" "prune with no --yes changes nothing"
pr --yes > "$T/py"; ok $? 0 "prune --yes exits 0"
tr=$(ls -d "$H"/board-prune-* 2>/dev/null | head -n 1)
ok "$([ ! -e "$A/p/a/P-old/evidence/shot.png" ] && [ -f "$tr/p/a/P-old/evidence/shot.png" ] && [ -f "$tr/p/a/P-old/scratch-1/sub/note.md" ] && echo trashed)" "trashed" "prune --yes moves each listed file and folder to the Trash under its board path"
for f in P-old/evidence/run.md P-old/evidence/linked.png P-old/evidence/linkdir/x.png P-old/evidence/keep/k.png P-old/bin/edge P-old/big.log P-young/evidence/shot.png P-open/evidence/shot.png P-only/evidence/only.png P-cut/evidence/run.md P-ghost/evidence/shot.png scratch-9/evidence/run.md P-old/evidence/.prok/scratch/state.json; do
  ok "$([ -f "$A/p/a/$f" ] && echo kept)" "kept" "prune keeps $f"
done
ok "$([ -d "$A/q" ] && s ls --all q | grep -c Q-1)" "1" "prune --yes leaves an idle topic on the board"
ok "$([ -f "$A/p/scratch-b/S-9/evidence/run.md" ] && echo kept)" "kept" "prune keeps a block whose own folder is named scratch-"
ok "$([ -f "$A/p/n/scratch-x/y/evidence/run.md" ] && echo kept)" "kept" "prune keeps a scratch- folder that holds an item folder"
ok "$([ -L "$tr/p/a/P-old/scratch-2/dead" ] && echo trashed)" "trashed" "prune --yes moves a scratch folder holding a dangling link"
for w in u1 u2; do mkdir -p "$T/$w/.workspace/board"; uv run "$B" --root "$T/$w/.workspace/board" add t a Z-1 --title z > /dev/null; mkdir -p "$T/$w/.workspace/board/artifacts/t/a/Z-1/evidence"; echo "$w" > "$T/$w/.workspace/board/artifacts/t/a/Z-1/evidence/s.png"; echo run > "$T/$w/.workspace/board/artifacts/t/a/Z-1/evidence/run.md"; sqlite3 "$T/$w/.workspace/board/board.db" "update item set status = 'done', since = '$d7'"; done
for w in u1 u2; do BOARD_TRASH="$T/trash2" uv run "$B" --root "$T/$w/.workspace/board" prune --yes > /dev/null; done
ok "$(cat "$T"/trash2/*/t/a/Z-1/evidence/s.png 2>/dev/null | sort | tr '\n' ' ')" "u1 u2 " "two prunes into one Trash keep both copies"
s check > /dev/null 2>&1; ok $? 0 "a pruned board passes check"

R=$T/rn
b add t c old --title 'renamed later' --status in-progress --owner dev > /dev/null; b add t c D-9 --title d --kind defect --fixes old > /dev/null
mkdir -p "$R/artifacts/t/c/old/evidence"; touch "$R/artifacts/t/c/old/evidence/a.png"
b rename old DPT-1 --jira DPT-1 > /dev/null; ok $? 0 "rename exits 0"
ok "$(f DPT-1 jira):$(f DPT-1 status):$(f DPT-1 owner)" "DPT-1:in progress:dev" "rename sets jira and keeps the status and the owner"
b show old > /dev/null 2>&1; ok $? 1 "the old id is gone after rename"
ok "$(b show DPT-1 | grep -c 'added\|renamed from old')" "2" "rename keeps the log and adds a line naming the old id"
ok "$(f D-9 fixes)" "DPT-1" "rename repoints a defect's fixes"
b rename D-9 D-9 --jira DPT-7 > /dev/null; ok "$?:$(f D-9 jira):$(f D-9 fixes)" "0:DPT-7:DPT-1" "rename to the same id with --jira sets only the ticket"
ok "$([ -f "$R/artifacts/t/c/DPT-1/evidence/a.png" ] && [ ! -d "$R/artifacts/t/c/old" ] && echo moved)" "moved" "rename moves the item folder"
b add t c taken --title t > /dev/null; b rename DPT-1 taken > /dev/null 2>&1; ok $? 1 "rename onto a taken id is refused"
ok "$(f DPT-1 status)" "in progress" "a refused rename leaves the item alone"
b rename taken evidence > /dev/null 2>&1; ok $? 1 "rename onto a reserved name is refused"
b rename taken T-2 > /dev/null; ok "$(f T-2 jira)" "" "rename of an item with no folder and no --jira works"
R=$T/board

P=$T/big; for n in 1 2 3; do uv run "$B" --root "$P" add t b "$n" --title "item $n" > /dev/null; done
for n in 1 2 3; do (for i in $(seq 1 100); do uv run "$B" --root "$P" mv "$n" in-progress --owner w --note "w$n-$i" > /dev/null 2>> "$T/par.err"; done) & done; wait
ok "$(wc -c < "$T/par.err" | tr -d ' ')" "0" "moves from parallel processes raise no error"
ok "$(sqlite3 "$P/board.db" "select count(*) from log where note like 'w%'")" "300" "moves from parallel processes keep every log row"
W=$T/wait; w() { uv run "$B" --root "$W" "$@"; }
w add t b X-1 --title blocker > /dev/null; w add t b X-1.8 --title 'longer id' > /dev/null; w add t b X-2 --title 'second blocker' > /dev/null
w add t b H-1 --title waiter --status on-hold --reason blocked --note 'after X-1 lands' > /dev/null
w add t b H-2 --title 'longer id waiter' --status on-hold --reason blocked --note 'waits on X-1.8' > /dev/null
w add t b H-3 --title 'not held' --status in-progress --note 'needs X-1 first' > /dev/null
w add t b H-4 --title 'old hold' --status on-hold --reason blocked --note 'after X-1' > /dev/null; w mv H-4 in-progress > /dev/null; w mv H-4 on-hold --reason waiting --note 'the user' > /dev/null
w log H-1 'still nothing' > /dev/null
mkdir -p "$W/artifacts/t/b/X-1/evidence"; echo ok > "$W/artifacts/t/b/X-1/evidence/run.md"
ok "$(w mv X-1 done | grep '^unblocked:' | tr '\n' ' ')" "unblocked: H-1 (t/b) is on hold naming X-1; move it on or log why it still waits " "done names only the item on hold that waits on it"
ok "$(w mv X-2 done --reason 'wont do' | grep -c '^unblocked:')" "0" "done names nothing when no held item waits on it"
w add t b H-5 --title 'waits on 2' --status on-hold --reason blocked --note 'needs X-2' > /dev/null; w mv X-2 in-progress > /dev/null
ok "$(w mv X-2 done --reason 'wont do' | grep -c '^unblocked: H-5')" "1" "done by a ruling also names the item that waits on it"
rm -rf "$T"; exit $fail
