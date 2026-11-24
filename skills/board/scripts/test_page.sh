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
# the item detail: evidence, other artifacts and docs, each file shown straight from the workspace
A=$R/artifacts/t/b/P-1; mkdir -p "$A/evidence/shots" "$W/docs/t"
printf '# Test run\n\n| case | result |\n| --- | --- |\n| refuses a blank title | pass |\n' > "$A/evidence/test-run.md"
printf '{"status":"ok","rows":2}' > "$A/evidence/payload.json"; printf 'a: 1\n' > "$A/evidence/config.yaml"
uv run python -c 'import base64,sys; open(sys.argv[1],"wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="))' "$A/evidence/shots/after.png"; cp "$A/evidence/shots/after.png" "$A/evidence/shots/hash#name.png"
printf '# Build notes\n\nthe first fix\n' > "$A/notes.md"; printf 'a\0b' > "$A/tool.dat"; mkdir "$A/1"; echo a > "$A/1/a.txt"
M=$R/artifacts/t/b/R-2; mkdir -p "$M/evidence" "$M/bulk"; echo proof > "$M/evidence/run.md"; for i in $(seq 1 101); do : > "$M/bulk/f$i.txt"; done
printf '# Plan\n\n## A first row\n\nonly in row a\n' > "$W/docs/t/plan.md"
printf -- '---\ntype: Topic\n---\n# Topic t\n\nwhat the topic is for\n' > "$W/docs/t/README.md"
sqlite3 "$R/board.db" "update item set rows = 'docs/t/plan.md#a-first-row' where id = 'P-1'; update item set rows = 'docs/t/gone.md' where id = 'R-1'; update topic set docs = 'docs/t' where id = 't'"
b view
js() { agent-browser --session "$S" eval "$1" 2> /dev/null | uv run python -c 'import json, sys; v = json.load(sys.stdin); print(v if isinstance(v, str) else json.dumps(v))'; }
until_() { agent-browser --session "$S" wait --fn "$1" > /dev/null 2>&1; }
detail() { # opens the item's detail on a fresh page and picks a tab
  agent-browser --session "$S" open "file://$W/board.html?q=" > /dev/null 2>&1; until_ "document.querySelector('section.column')"
  js "[...document.querySelectorAll('.card')].find(c => c.querySelector('.id').textContent === '$1').querySelector('.open').click()" > /dev/null
  [ -n "$2" ] && js "[...document.querySelectorAll('.tabs button')].find(b => b.textContent.startsWith('$2')).click()" > /dev/null
}
pick() { js "[...document.querySelectorAll('.file-list button')].find(b => b.querySelector('.name').textContent === '$1').click()" > /dev/null; }
frame() { # the text the frame in the viewer shows, read from the browser's own frame tree
  until_ "document.querySelector('.viewer iframe')"; agent-browser --session "$S" wait 300 > /dev/null 2>&1
  agent-browser --session "$S" snapshot 2> /dev/null | tr '\n' ' '; }
shown() { js "(f => f ? decodeURIComponent(f.getAttribute('src')) + (f.hasAttribute('sandbox') ? ' sandboxed' : ' open') : 'no frame')(document.querySelector('.viewer iframe'))"; }
detail P-1
ok "$(js "[...document.querySelectorAll('.tabs button')].map(b => b.innerText.replace(/\\s+/g, ' ')).join(',')")" "Overview,Evidence 5,Artifacts 3,Docs 2" "the detail has a tab per kind with its file count"
ok "$(js "document.querySelector('.log li') ? 'log' : 'none'")" "log" "the overview tab keeps the log"
detail P-1 Evidence
ok "$(js "[...document.querySelectorAll('.file-list h4, .file-list .name')].map(n => n.textContent).join(',')")" "config.yaml,payload.json,test-run.md,shots/,after.png,hash#name.png" "the evidence lists every file under evidence/, grouped by folder"
pick test-run.md
ok "$(shown)" ".workspace/board/artifacts/t/b/P-1/evidence/test-run.md sandboxed" "a text file shows in a frame on the file itself, which cannot download"
ok "$(frame | grep -c 'refuses a blank title | pass')" "1" "the frame shows the file's text"
pick after.png; until_ "document.querySelector('.viewer img')?.complete"
ok "$(js "document.querySelector('.viewer img').naturalWidth")" "1" "an image shows inline from its file"
pick 'hash#name.png'; until_ "document.querySelector('.viewer img')?.complete"
ok "$(js "document.querySelector('.viewer img').naturalWidth")" "1" "an image whose name holds a # shows too"
pick config.yaml
ok "$(js "document.querySelector('.viewer .note').textContent")$(shown)" "The browser cannot show a .yaml file in the page. Open .workspace/board/artifacts/t/b/P-1/evidence/config.yamlno frame" "a type the browser would download is named with its path, not framed"
detail P-1 Artifacts
ok "$(js "[...document.querySelectorAll('.file-list h4, .file-list .name')].map(n => n.textContent).join(',')")" "notes.md,tool.dat,1/,a.txt" "a file of the item folder lists before a sub-folder's heading, whatever the folder is named"
ok "$(js "document.querySelector('.viewer-head').innerText.replace(/\\s+/g, ' ')")|$(frame | grep -c 'the first fix')" "notes.md 29 B|1" "another artifact shows with its name, its size and its text"
printf '# Build notes\n\nthe second fix\n' > "$A/notes.md"; pick tool.dat; pick notes.md
ok "$(frame | grep -c 'the second fix')" "1" "a file changed after the board write shows its new text, with no rebuild"
detail P-1 Docs
ok "$(shown)|$(frame | grep -c 'only in row a')" "docs/t/plan.md sandboxed|1" "the plan row opens its plan doc"
pick 'Topic doc'
ok "$(shown)|$(frame | grep -c 'what the topic is for')" "docs/t/README.md sandboxed|1" "the topic's docs folder opens its README"
detail R-1 Docs
ok "$(js "document.querySelector('.viewer .note').textContent")" "docs/t/gone.md is not on this machine, or cannot be read." "a plan row whose doc is gone says so"
detail R-2 Evidence
ok "$(js "document.querySelector('.file-list .name').textContent + '|' + (document.querySelector('.file-list .note')?.textContent || 'no note')")" "run.md|no note" "evidence listed in full shows no unlisted note"
detail R-2 Artifacts
ok "$(js "document.querySelector('.file-list .note').textContent")" "2 more not listed, in the item folder" "artifacts past the listed files are counted on the artifacts tab"
detail T-1 Evidence; until_ "document.querySelector('.panel .note')"
ok "$(js "document.querySelector('.panel .note').textContent")" "No evidence yet: nothing under evidence/ and no evidence path." "an item with no folder says it has no evidence"
ok "$(grep -c 'src="http' "$T/dom.html")$(ls -A "$W/.workspace" | tr '\n' ',')" "0board," "the page loads nothing from the network, and nothing but the board is generated"
agent-browser --session "$S" close > /dev/null 2>&1; rm -rf "$T"; exit $fail
