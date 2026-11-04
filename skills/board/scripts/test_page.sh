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
agent-browser --session "$S" close > /dev/null 2>&1; rm -rf "$T"; exit $fail
