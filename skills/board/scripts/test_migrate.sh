#!/bin/sh
# Builds a markdown board with every retired status, each dropped ruling word, a ticket on its topic, hand-written log lines
# and one id held in more than one topic; migrates it; diffs the mapped old json against the new json. Prints ok or FAIL per check.
B=${B:-$(dirname "$0")/board.py}; OLD=${OLD:-$(dirname "$0")/legacy/board_md.py}; C=$(dirname "$0")/migrate_check.py
T=$(mktemp -d); R=$T/board
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
item() { # topic blockfolder id status kind extra-frontmatter... then the log on stdin
  d=$R/$1/$2/$3; [ -n "$2" ] || d=$R/$1/$3; mkdir -p "$d"; { printf -- '---\nid: %s\nkind: %s\ntitle: item %s\nstatus: %s\nowner: o\nsince: 2026-10-01 10:00\nsize: \nrows: \nfixes: %s\nlanded: \nevidence: \njira: \npr: \n---\nLinks: x\n\n' "$3" "$5" "$3" "$4" "$6"; cat; } > "$d/item.md"; }
mkdir -p "$R/t/b" "$R/u/13-things"; printf -- '---\nid: t\ntitle: Topic T\ndocs: docs/t\njira: K-1\n---\n' > "$R/t/topic.md"
printf -- '---\nid: b\ntitle: Block B\ndocs: \njira: \n---\n' > "$R/t/b/block.md"; printf -- '---\nid: 13\ntitle: Things\ndocs: \njira: \n---\n' > "$R/u/13-things/block.md"
item t b 1.1 backlog item "" <<'EOF2'
- 2026-10-01 10:00 backlog: added
EOF2
item t b 1.2 specified item "" <<'EOF2'
- 2026-10-01 10:00 backlog: added
- 2026-10-02 10:00 specified (o): brief ready
EOF2
item t b 1.3 building item "" <<'EOF2'
- 2026-10-01 10:00 backlog: added
- 2026-10-02 10:00 building (o): started
- 2026-10-02 review (reviewer): a hand-written line with no time
- a line with no date at all
EOF2
item t b 1.4 built item "" <<'EOF2'
- 2026-10-02 10:00 built (o): gate green
- 2026-10-02 11:00 built locally on a branch, with no colon after the word
EOF2
item t b 1.5 testing item "" <<'EOF2'
- 2026-10-02 10:00 testing: landed abc
EOF2
item t b 1.6 blocked item "" <<'EOF2'
- 2026-10-02 10:00 blocked (o): needs a ruling
EOF2
item t b 1.7 done item "" <<'EOF2'
- 2026-10-02 10:00 done (o): proof in place
- 2026-10-03 10:00 landed def
EOF2
mkdir -p "$R/t/b/1.7/artifacts/evidence"; touch "$R/t/b/1.7/artifacts/evidence/run.md"
item t b D-1 dropped defect 1.1 <<'EOF2'
- 2026-10-02 10:00 dropped (o): ruled wontfix, nobody meets it
EOF2
item t b D-2 dropped defect "" <<'EOF2'
- 2026-10-02 10:00 dropped (o): a duplicate of D-1
EOF2
item t b D-3 dropped defect "" <<'EOF2'
- 2026-10-02 10:00 dropped (o): this is by spec
EOF2
item t b D-4 dropped defect "" <<'EOF2'
- 2026-10-02 10:00 dropped (o): a known limit of the vendor
EOF2
item t b D-5 dropped defect "" <<'EOF2'
- 2026-10-02 10:00 dropped (o): no words that match
EOF2
item t "" K-9 backlog item "" <<'EOF2'
- 2026-10-01 10:00 backlog: added
EOF2
item u 13-things 1.1 building item "" <<'EOF2'
- 2026-10-02 10:00 building (o): the other 1.1
EOF2
item u 13-things D-6 backlog defect 1.1 <<'EOF2'
- 2026-10-02 10:00 backlog: added
EOF2
sed -i '' 's|^evidence: $|evidence: ../1.1/artifacts/evidence/run.md|' "$R/u/13-things/D-6/item.md"
item u 13-things D-7 done defect "" <<'EOF2'
- 2026-10-02 10:00 done (o): proof in the sibling
EOF2
sed -i '' "s|^evidence: \$|evidence: $R/u/13-things/1.1/artifacts/evidence/run.md|" "$R/u/13-things/D-7/item.md"
mkdir -p "$R/u/13-things/1.1/artifacts/evidence"; touch "$R/u/13-things/1.1/artifacts/evidence/run.md"
mkdir -p "$R/t/b/BAD"; printf -- '---\nid: BAD\nkind: bug\ntitle: a kind outside the table\nstatus: backlog\n---\n' > "$R/t/b/BAD/item.md"
uv run "$B" --root "$R" migrate > /dev/null 2>&1; ok $? 1 "migrate exits 1 on a kind outside the table"
ok "$([ -e "$R/board.db" ] && echo left || echo none)/$([ -d "$R/t/b/1.1" ] && echo kept || echo moved)" "none/kept" "a failed migrate leaves no board.db and renames no folder"
rm -r "$R/t/b/BAD"
uv run "$OLD" --root "$R" json > "$T/old.json"
uv run "$B" --root "$R" migrate > "$T/out" 2>&1; ok $? 0 "migrate exits 0"
ok "$(tail -1 "$T/out")" "migrated 2 topics, 2 blocks, 16 items, 22 log lines into $R/board.db" "migrate prints the counts"
uv run "$B" --root "$R" json > "$T/new.json"
uv run "$C" "$T/old.json" "$T/new.json" "$R" > "$T/diff"; rc=$?; ok $rc 0 "the mapped old json equals the new json"; [ $rc = 0 ] || cat "$T/diff"; [ $? = 0 ] || cat "$T/diff"
ok "$(tail -1 "$T/diff")" "16 old items, 16 new items, 0 differences" "the comparer counts every item"
f() { uv run "$B" --root "$R" show "$1" | sed -n "s/^$2: //p" | head -n 1; }
ok "$(f 1.2 status)/$(f 1.2 reason)" "todo/specified" "specified becomes todo with reason specified"
ok "$(f 1.5 status)/$(f 1.5 reason)" "in review/testing" "testing becomes in review with reason testing"
ok "$(f 1.6 status)/$(f 1.6 reason)" "on hold/blocked" "blocked becomes on hold with reason blocked"
ok "$(f D-1 reason),$(f D-2 reason),$(f D-3 reason),$(f D-4 reason),$(f D-5 reason)" "wont do,duplicate,spec,known,wont do" "dropped takes the ruling word of its log line, wont do with none"
ok "$(f t.1.1 topic)/$(f u.1.1 topic)" "t/u" "an id held in more than one topic is prefixed with its topic"
ok "$([ -d "$R/t/b/t.1.1" ] && [ -d "$R/u/13-things/u.1.1" ] && [ ! -d "$R/t/b/1.1" ] && echo moved)" "moved" "the renamed items' folders follow"
ok "$(f D-1 fixes)/$(f D-6 fixes)" "t.1.1/u.1.1" "fixes follows the rename within its topic"
ok "$(uv run "$B" --root "$R" show 1.3 | grep -c 'review (reviewer): a hand-written line with no time')" "1" "a log line with no time is kept whole"
ok "$(uv run "$B" --root "$R" show 1.3 | grep -c '^- a line with no date at all$')" "1" "a log line with no date is kept whole"
ok "$(uv run "$B" --root "$R" show 1.7 | grep -c '^- 2026-10-03 10:00 landed def$')" "1" "a landed line on a done item is kept whole"
ok "$(sqlite3 "$R/board.db" "select id, folder from block where topic = 'u'")" "13|13-things" "a block keeps its id and its folder name"
ok "$(sqlite3 "$R/board.db" "select title, docs, jira from topic where id = 't'")" "Topic T|docs/t|K-1" "a topic keeps its fields"
ok "$(f K-9 block)" "" "a ticket stays on its topic"
ok "$(uv run "$B" --root "$R" show 1.4 | grep -c '^- 2026-10-02 11:00 built locally on a branch, with no colon after the word$')" "1" "a status word with free text after it is no status and stays whole"
ok "$(f D-6 evidence)" "../u.1.1/artifacts/evidence/run.md" "an evidence: path through a renamed folder is rewritten"
ok "$(f D-7 evidence)" "$R/u/13-things/u.1.1/artifacts/evidence/run.md" "an absolute evidence: path through a renamed folder is rewritten and stays absolute"
uv run "$B" --root "$R" migrate > /dev/null 2>&1; ok $? 1 "migrate refuses a root that holds board.db"
mkdir -p "$R/artifacts"; mv "$R/t" "$R/u" "$R/artifacts/"
for i in t/b/1.7 u/13-things/u.1.1; do mv "$R/artifacts/$i/artifacts/evidence" "$R/artifacts/$i/evidence"; rmdir "$R/artifacts/$i/artifacts"; done
sqlite3 "$R/board.db" "update item set evidence = '$R/artifacts/u/13-things/u.1.1/evidence/run.md' where id = 'D-7'"
uv run "$B" --root "$R" check > "$T/check" 2>&1; ok $? 0 "the migrated board passes check once its folders sit in the artifacts/ layout"
rm -rf "$T"; exit $fail
