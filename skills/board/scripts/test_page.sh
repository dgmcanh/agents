#!/bin/sh
# Renders board.html from a temp board with an item in every status in agent-browser's Chrome over file://, waits for the
# columns, and checks the DOM. Needs agent-browser. Prints ok or FAIL per check; exits 1 on any FAIL.
B=${B:-$(dirname "$0")/board.py}
command -v agent-browser > /dev/null || { echo "skip: no agent-browser on PATH"; exit 0; }
S=$(agent-browser session id --scope worktree --prefix test-page)
T=$(mktemp -d); W=$T/ws; R=$W/.workspace/board
unset CLAUDE_CODE_SESSION_ID
b() { uv run "$B" --root "$R" "$@"; }
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
dom() { # the page as rendered once its script built the columns
  agent-browser --session "$S" open "$1" > /dev/null 2>&1
  agent-browser --session "$S" wait --fn "document.querySelector('section.column')" > /dev/null 2>&1
  agent-browser --session "$S" eval "document.documentElement.outerHTML" 2> /dev/null | uv run python -c 'import json, sys; print(json.load(sys.stdin))'
}
mkdir -p "$R"; echo 'https://example.atlassian.net/browse/' > "$R/.jira-site"
b add t b T-1 --title 'a todo item' > /dev/null
b add t b T-2 --title 'a specified item' --status todo --reason specified > /dev/null
b add t b H-1 --title 'a held item' --status on-hold --reason blocked --owner o --note 'waits for a ruling on the fee' > /dev/null
b add t b P-1 --title 'a running item' --status in-progress --owner o --jira K-9 > /dev/null
b add t b R-1 --title 'a reviewed item' --status in-review --owner o --pr https://github.com/o/r/pull/7 > /dev/null
b add t b R-2 --title 'a landed item' --status in-review --reason testing --owner o > /dev/null
b add t b D-1 --title 'a finished defect' --kind defect --fixes P-1 --status done --reason 'wont do' > /dev/null
b add u c U-1 --title 'another topic' --status in-progress --owner o > /dev/null
b add u c brillenschutz-year2-invoice --title 'a long id' --size M --status on-hold --reason blocked --owner o > /dev/null
agent-browser --session "$S" set viewport 1280 800 > /dev/null 2>&1
dom "file://$W/board.html" > "$T/dom.html"
cols() { grep -o 'aria-label="[^"]*" style="--hue' "$1" | sed 's/aria-label="//; s/" style.*//' | tr '\n' ','; }
ok "$(cols "$T/dom.html")" "todo,on hold,in progress,in review," "a column per open status, done hidden"
ok "$(grep -o 'class="id">' "$T/dom.html" | wc -l | tr -d ' ')" "8" "a card per item that is not done"
ok "$(grep -o 'class="badge reason-tag"[^>]*>[^<]*' "$T/dom.html" | sed 's/.*>//' | tr '\n' ',')" "specified,blocked,blocked,testing," "a reasoned card shows its reason tag"
ok "$(grep -o 'class="reason">[^<]*' "$T/dom.html" | sed 's/.*>//')" "waits for a ruling on the fee" "an on hold card shows its last log note"
ok "$(grep -c 'src="http' "$T/dom.html")" "0" "the page loads nothing from the network"
ok "$(grep -o '<h1 id="title">[^<]*' "$T/dom.html" | sed 's/.*>//')/$(grep -o '<title>[^<]*' "$T/dom.html" | sed 's/.*>//')" "ws/ws" "the title is the workspace folder's name"
fits=$(agent-browser --session "$S" eval "[...document.querySelectorAll('.card')].every(c => { const col = c.closest('.column').getBoundingClientRect(), r = c.getBoundingClientRect(), kids = [...c.querySelectorAll('.top *')]; return r.right <= col.right + 0.5 && kids.every(k => k.getBoundingClientRect().right <= r.right) })" 2> /dev/null)
row1=$(agent-browser --session "$S" eval "[...document.querySelectorAll('.card')].every(c => { const box = (s) => c.querySelector(s).getBoundingClientRect(), id = box('.id'), age = box('.age'), cp = box('.copy'); return Math.abs(age.top - id.top) < 2 && Math.abs(cp.top + cp.height / 2 - age.top - age.height / 2) < 3 })" 2> /dev/null)
ok "$fits" "true" "a card with a long id and tags stays inside its column"
ok "$row1" "true" "the age and the copy button stay on the id's line when the tags wrap"
dom "file://$W/board.html?topic=t&q=finished&defects=1&closed=1" > "$T/dom2.html"
ok "$(cols "$T/dom2.html")" "todo,on hold,in progress,in review,done," "closed=1 shows the done column"
ok "$(grep -o 'class="id">[^<]*' "$T/dom2.html" | sed 's/.*>//' | tr '\n' ',')" "D-1," "topic, words and defects filter the cards"
ok "$(grep -o 'class="id">[^<]*' "$T/dom.html" | sed 's/.*>//' | grep -c 'U-1')" "1" "with no topic filter the other topic's card shows"
# the item detail: evidence, other artifacts and docs shown inline, by kind
A=$R/artifacts/t/b/P-1; mkdir -p "$A/evidence/shots" "$W/docs/t"
printf '# Test run\n\n| case | result |\n| --- | --- |\n| refuses a blank title | pass |\n' > "$A/evidence/test-run.md"
printf '{"status":"ok","rows":2}' > "$A/evidence/payload.json"
uv run python -c 'import base64,sys; open(sys.argv[1],"wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="))' "$A/evidence/shots/after.png"; cp "$A/evidence/shots/after.png" "$A/evidence/shots/hash#name.png"
uv run python -c 'import sys; open(sys.argv[1],"w").write("x" * 300000 + "\nthe last line\n")' "$A/evidence/run.log"
printf '# Build notes\n\nthe first fix\n' > "$A/notes.md"; printf 'a\0b' > "$A/tool.bin"
printf '# Plan\n\n## A first row\n\nonly in row a\n\n## B second row\n\nonly in row b\n\n### B detail\n\nstill in row b\n\n## C third row\n\nonly in row c\n' > "$W/docs/t/plan.md"
printf -- '---\ntype: Topic\n---\n# Topic t\n\nwhat the topic is for\n' > "$W/docs/t/README.md"
sqlite3 "$R/board.db" "update item set rows = 'docs/t/plan.md#b-second-row' where id = 'P-1'; update topic set docs = 'docs/t' where id = 't'"
b view
js() { agent-browser --session "$S" eval "$1" 2> /dev/null | uv run python -c 'import json, sys; v = json.load(sys.stdin); print(v if isinstance(v, str) else json.dumps(v))'; }
until_() { agent-browser --session "$S" wait --fn "$1" > /dev/null 2>&1; }
detail() { # opens the item's detail on a fresh page and picks a tab
  agent-browser --session "$S" open "file://$W/board.html?q=" > /dev/null 2>&1; until_ "document.querySelector('section.column')"
  js "[...document.querySelectorAll('.card')].find(c => c.querySelector('.id').textContent === '$1').querySelector('.open').click()" > /dev/null
  [ -n "$2" ] && js "[...document.querySelectorAll('.tabs button')].find(b => b.textContent.startsWith('$2')).click()" > /dev/null
}
pick() { js "[...document.querySelectorAll('.file-list button')].find(b => b.querySelector('.name').textContent === '$1').click()" > /dev/null; }
viewer='document.querySelector(".viewer")?.innerText || document.querySelector(".panel")?.innerText'
detail P-1
ok "$(js "[...document.querySelectorAll('.tabs button')].map(b => b.innerText.replace(/\\s+/g, ' ')).join(',')")" "Overview,Evidence 5,Artifacts 2,Docs 2" "the detail has a tab per kind with its file count"
ok "$(js "document.querySelector('.log li') ? 'log' : 'none'")" "log" "the overview tab keeps the log"
detail P-1 Evidence; until_ "document.querySelector('.viewer table')"
ok "$(js "[...document.querySelectorAll('.file-list h4, .file-list .name')].map(n => n.textContent).join(',')")" "payload.json,run.log,test-run.md,shots/,after.png,hash#name.png" "the evidence lists every file under evidence/, grouped by folder"
pick test-run.md; until_ "document.querySelector('.viewer td')"
ok "$(js "[...document.querySelectorAll('.viewer h1, .viewer th, .viewer td')].map(n => n.textContent).join('|')")" "Test run|case|result|refuses a blank title|pass" "a markdown file shows as headings and a table, not as source"
pick payload.json
ok "$(js "document.querySelector('.viewer pre').textContent")" '{
  "status": "ok",
  "rows": 2
}' "a JSON file shows indented"
pick after.png; until_ "document.querySelector('.viewer img')?.complete"
ok "$(js "document.querySelector('.viewer img').naturalWidth")" "1" "an image shows inline from its file"
pick 'hash#name.png'; until_ "document.querySelector('.viewer img')?.complete"
ok "$(js "document.querySelector('.viewer img').naturalWidth")" "1" "an image whose name holds a # shows too"
pick run.log
ok "$(js "document.querySelector('.viewer pre').textContent.trim().endsWith('the last line') && /last .* shown/.test(document.querySelector('.viewer-head').innerText)")" "true" "a log past the cap shows its tail and says it is cut"
detail P-1 Artifacts; until_ "document.querySelector('.viewer h1')"
ok "$(js "$viewer" | tr '\n' ' ' | sed 's/  */ /g; s/ $//')" "notes.md 29 B Build notes the first fix" "another artifact shows inline with its name and size"
pick tool.bin
ok "$(js "document.querySelector('.viewer .note').textContent")" "A binary file; nothing to show as text." "a binary file is named, not dumped"
detail P-1 Docs; until_ "document.querySelector('.viewer .md')"
ok "$(js "document.querySelector('.viewer .md').innerText.replace(/\\s+/g, ' ').trim()")" "B second row only in row b B detail still in row b" "the plan row shows only its own section of the plan doc"
pick 'Topic doc'; until_ "document.querySelector('.viewer .md h1')"
ok "$(js "document.querySelector('.viewer .md').innerText.replace(/\\s+/g, ' ').trim()")" "Topic t what the topic is for" "the topic's docs folder shows its README, front matter left out"
detail T-1 Evidence; until_ "document.querySelector('.panel .note')"
ok "$(js "document.querySelector('.panel .note').textContent")" "No evidence yet: nothing under evidence/ and no evidence path." "an item with no folder says it has no evidence"
printf '# Build notes\n\nthe second fix\n' > "$A/notes.md"; touch -t 203001010000 "$A/notes.md"; b view
detail P-1 Artifacts; until_ "document.querySelector('.viewer h1')"
ok "$(js "document.querySelector('.viewer p').textContent")" "the second fix" "a changed file shows its new text after the next board write"
ok "$(grep -c 'src="http' "$T/dom.html")$(grep -rc 'http' "$W/.workspace/board-detail" | grep -vc ':0$')" "00" "the detail files load nothing from the network"
n=$(ls "$W/.workspace/board-detail" | wc -l); b rm u > /dev/null; b view
ok "$(( n - $(ls "$W/.workspace/board-detail" | wc -l) ))" "2" "a removed topic's items lose their detail files"
agent-browser --session "$S" close > /dev/null 2>&1; rm -rf "$T"; exit $fail
