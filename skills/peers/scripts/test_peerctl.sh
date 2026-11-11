#!/bin/sh
# Checks peerctl against a fake claude on its own tmux server; prints FAIL lines and exits 1 on any.
P=${P:-$(dirname "$0")/peerctl.py}
export PEERCTL_SOCKET=pc-test-$$
unset TERM_PROGRAM PEERCTL_TABS CLAUDE_LAUNCHER PEER_TABS_SOCK   # no VS Code tab for a fake peer, even when the suite runs inside a tabbed peer
FAKE=$(mktemp -d)
cat > "$FAKE/claude" <<'FAKE_EOF'
#!/bin/sh
# echoes its lines after a ❯ prompt; pc-slow draws it after 2 s, pc-prompt asks a permission question, pc-crash exits 3, pc-hang ignores /exit
case "$*" in *pc-slow*) sleep 2;; esac
echo "fake claude $* tabs=${PEERCTL_TABS:-unset} sock=${PEER_TABS_SOCK:-unset} cfg=${CLAUDE_CONFIG_DIR:-unset} ❯"
case "$*" in *pc-crash*) exit 3;; *pc-prompt*) echo "Do you want to proceed?";; esac
while IFS= read -r l; do echo "$l"; [ "$l" = /exit ] && case "$*" in *pc-hang*) ;; *) exit 0;; esac; done
FAKE_EOF
chmod +x "$FAKE/claude"
printf '#!/bin/sh\nprintf "%%s\\n" "$*" >> "$(dirname "$0")/open.log"\n' > "$FAKE/open" && chmod +x "$FAKE/open"   # stands in for macOS open
export PATH="$FAKE:$PATH"
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }
has() { case "$1" in *"$2"*) return 0;; *) return 1;; esac; }
refused() { # refused <label> <args...>: exits non-zero and starts nothing
  label=$1; shift
  out=$(uv run "$P" "$@" 2>&1); code=$?
  if [ "$code" != 0 ] && [ -z "$(uv run "$P" list)" ]; then ok "$label refused"; else bad "$label: exit $code, list: $(uv run "$P" list)"; fi
}
refused "start --help" start --help
refused "start with no name" start
refused "an unknown option" start pc-test --bogus 1
refused "an option with no value" start pc-test --model
refused "a haiku peer" start pc-test --model claude-haiku-4-5-20251001
refused "a haiku peer by alias" start pc-test --model Haiku
refused "a peer named self, the word context reads as this session" start self

uv run "$P" start pc-fake --cwd "$FAKE" >/dev/null; sleep 1
has "$(uv run "$P" screen pc-fake)" "--model opus" && ok "start: a peer runs on opus by default" || bad "start: default model: $(uv run "$P" screen pc-fake)"
has "$(uv run "$P" list)" "pc-fake alive" && ok "start: list shows the peer alive" || bad "start: list: $(uv run "$P" list)"
has "$(tmux -L "$PEERCTL_SOCKET" list-windows -t =peers -F '#{window_name}')" pc-fake && ok "start: the peer is a window of session peers, where a person attaches" || bad "start: no window pc-fake in session peers"
[ "$(tmux -L "$PEERCTL_SOCKET" display -p -t 'peers:' '#{window_name}')" = pc-fake ] && ok "start: with nobody attached, the new peer is the current window" || bad "start: current window $(tmux -L "$PEERCTL_SOCKET" display -p -t 'peers:' '#{window_name}')"
if uv run "$P" start pc-fake --cwd "$FAKE" >/dev/null 2>&1; then bad "start on a live name was accepted"; else has "$(uv run "$P" list)" "pc-fake alive" && ok "start on a live name refused, the peer untouched" || bad "start on a live name killed the peer"; fi

uv run "$P" type pc-fake hello there; sleep 1
has "$(uv run "$P" screen pc-fake)" "hello there" && ok "type: the peer got the line and screen shows its answer" || bad "type: screen: $(uv run "$P" screen pc-fake)"
uv run "$P" key pc-fake esc; sleep 1
has "$(uv run "$P" screen pc-fake)" '^[' && ok "key esc reaches the peer" || bad "key esc: screen: $(uv run "$P" screen pc-fake)"
uv run "$P" key pc-fake enter
uv run "$P" start pc-slow --cwd "$FAKE" >/dev/null; t0=$(date +%s); uv run "$P" type pc-slow late hello; t1=$(date +%s)
[ $((t1 - t0)) -ge 2 ] && has "$(uv run "$P" screen pc-slow)" "late hello" && ok "type right after start waits for the input prompt before it types" || bad "type did not wait for the prompt: $((t1 - t0)) s, screen: $(uv run "$P" screen pc-slow)"
has "$(uv run "$P" context pc-fake)" "no transcript yet" && ok "context on a peer with no transcript" || bad "context: $(uv run "$P" context pc-fake 2>&1)"
echo done > "$FAKE/done.txt"
has "$(uv run "$P" watch pc-fake "$FAKE/done.txt" 1)" "wrote $FAKE/done.txt" && ok "watch returns on the file" || bad "watch on the file"

uv run "$P" start pc-prompt --cwd "$FAKE" >/dev/null; sleep 1
has "$(uv run "$P" watch pc-prompt "" 1)" "permission prompt" && ok "watch returns at a permission prompt" || bad "watch at a prompt"
uv run "$P" focus pc-fake
[ "$(tmux -L "$PEERCTL_SOCKET" display -p -t 'peers:' '#{window_name}')" = pc-fake ] && ok "focus makes the peer the current window" || bad "focus: current window $(tmux -L "$PEERCTL_SOCKET" display -p -t 'peers:' '#{window_name}')"

uv run "$P" start pc-bg --cwd "$FAKE" >/dev/null; sleep 1
sid=$(uv run "$P" screen pc-bg | sed -n 's/.*--session-id \([^ ]*\).*/\1/p' | head -1)
TD="$HOME/.claude/projects/$(printf %s "$FAKE" | sed 's/[^A-Za-z0-9]/-/g')"; mkdir -p "$TD"
printf '%s\n' '{"type":"system","subtype":"turn_duration","pendingBackgroundAgentCount":1}' > "$TD/$sid.jsonl"
has "$(uv run "$P" watch pc-bg "" 0.2)" "still working" && ok "watch keeps waiting while the peer's background agent runs" || bad "watch on a pending background agent"
printf '%s\n' '{"type":"system","subtype":"turn_duration","pendingBackgroundAgentCount":0}' > "$TD/$sid.jsonl"
has "$(uv run "$P" watch pc-bg "" 0.2)" "ended its turn" && ok "watch returns when the turn ends with no background agent" || bad "watch on an ended turn"
rm -rf "$TD"

uv run "$P" start pc-crash --cwd "$FAKE" >/dev/null; sleep 1
has "$(uv run "$P" list)" "pc-crash dead" && ok "a crashed peer stays listed as dead" || bad "crash: list: $(uv run "$P" list)"
has "$(uv run "$P" screen pc-crash)" "fake claude" && ok "a crashed peer keeps its output on screen" || bad "crash: screen: $(uv run "$P" screen pc-crash)"
has "$(uv run "$P" watch pc-crash "" 1)" "exited" && ok "watch reports the exit" || bad "watch on a dead peer"
uv run "$P" start pc-crash --cwd "$FAKE" >/dev/null 2>&1 && ok "a dead name is free to start again" || bad "start on a dead name refused"

T=$(mktemp)
printf '%s\n' '{"type":"assistant","message":{"usage":{"input_tokens":100,"cache_read_input_tokens":300,"cache_creation_input_tokens":0}}}' > "$T"
has "$(uv run "$P" context "$T" 1000 2>&1)" "400 of 1000 tokens" && ok "context reads a transcript file" || bad "context on a transcript file: $(uv run "$P" context "$T" 1000 2>&1)"
rm -f "$T"

has "$(uv run "$P" stop pc-fake)" "exited on /exit" && ok "stop: the peer leaves on /exit" || bad "stop pc-fake"
has "$(uv run "$P" list)" "pc-fake" && bad "stop left pc-fake listed" || ok "stop: the window is gone"
has "$(uv run "$P" stop pc-crash)" "had exited" && ok "stop removes a dead window" || bad "stop pc-crash"
uv run "$P" start pc-hang --cwd "$FAKE" >/dev/null; sleep 1
has "$(uv run "$P" stop pc-hang)" "stopped by kill-window" && ok "stop kills a peer that ignores /exit" || bad "stop pc-hang"
has "$(uv run "$P" list)" "pc-hang" && bad "stop left pc-hang listed" || ok "stop: the hung window is gone"

uv run "$P" start pc-leave --cwd "$FAKE" >/dev/null; sleep 1
has "$(uv run "$P" exit pc-leave 1)" "/exit arrives in 1 s" && ok "exit: announces the delayed /exit" || bad "exit pc-leave"
sleep 4
has "$(uv run "$P" list)" "pc-leave" && bad "exit: pc-leave still listed after the delay" || ok "exit: the peer left by itself after the delay"

out=$(PEERCTL_TABS=1 uv run "$P" start pc-tab --cwd "$FAKE"); sleep 1
has "$out" "VS Code tab opened" && ok "start in a tabbed chain says it opened a tab" || bad "tabbed start: $out"
has "$(cat "$FAKE/open.log" 2>&1)" "-g vscode://canhdm.peer-tabs/open?name=pc-tab&socket=$PEERCTL_SOCKET" && ok "start opens the peer-tabs URI" || bad "open.log: $(cat "$FAKE/open.log" 2>&1)"
has "$(uv run "$P" screen pc-tab)" "tabs=1" && ok "a peer of a tabbed chain inherits the tab setting" || bad "tab env: $(uv run "$P" screen pc-tab)"
[ "$(wc -l < "$FAKE/open.log" | tr -d ' ')" = 1 ] && ok "a start outside a tabbed chain opens no tab" || bad "open.log has $(wc -l < "$FAKE/open.log") lines"
tmux -L "$PEERCTL_SOCKET" new-window -d -n pc-caller "PATH=\"$PATH\" PEERCTL_SOCKET=$PEERCTL_SOCKET PEERCTL_TABS=1 uv run \"$P\" focus pc-tab"; sleep 2
has "$(cat "$FAKE/open.log")" "-g vscode://canhdm.peer-tabs/focus?name=pc-tab&socket=$PEERCTL_SOCKET&from=pc-caller" && ok "focus from a peer's window names the caller, so its tab takes the view only when the caller's holds it" || bad "focus open.log: $(cat "$FAKE/open.log")"
uv run "$P" focus pc-tab
[ "$(wc -l < "$FAKE/open.log" | tr -d ' ')" = 2 ] && ok "focus outside a tabbed chain asks for no tab" || bad "focus outside tabs: open.log has $(wc -l < "$FAKE/open.log") lines"

# a window's peer-tabs socket: a start from a terminal that has PEER_TABS_SOCK reaches that window, not the active one
uv run python -c 'import socket, sys
s = socket.socket(socket.AF_UNIX); s.bind(sys.argv[1]); s.listen()
while True:
    c, _ = s.accept(); open(sys.argv[2], "a").write(c.recv(4096).decode()); c.close()' "$FAKE/pt.sock" "$FAKE/sock.log" & srv=$!; sleep 1
CLAUDE_CONFIG_DIR="$FAKE/cfg" PEER_TABS_SOCK="$FAKE/pt.sock" PEERCTL_TABS=1 uv run "$P" start pc-sock --cwd "$FAKE" >/dev/null; sleep 1
has "$(cat "$FAKE/sock.log" 2>&1)" "vscode://canhdm.peer-tabs/open?name=pc-sock&socket=$PEERCTL_SOCKET" && ok "start with PEER_TABS_SOCK reaches the window's own socket" || bad "sock.log: $(cat "$FAKE/sock.log" 2>&1)"
[ "$(wc -l < "$FAKE/open.log" | tr -d ' ')" = 2 ] && ok "start over the socket opens no URI" || bad "open.log grew to $(wc -l < "$FAKE/open.log") lines"
has "$(uv run "$P" screen pc-sock)" "sock=$FAKE/pt.sock" && ok "a peer inherits the caller's PEER_TABS_SOCK, so its own peers land in the same window" || bad "sock env: $(uv run "$P" screen pc-sock)"
has "$(uv run "$P" screen pc-sock)" "cfg=$FAKE/cfg" && ok "a peer keeps the caller's CLAUDE_CONFIG_DIR on a running server, so it stays on the same Claude account" || bad "cfg env: $(uv run "$P" screen pc-sock)"
printf '#!/bin/sh\necho launcher=$CLAUDE_LAUNCHER\nexec claude "$@"\n' > "$FAKE/launch" && chmod +x "$FAKE/launch"
CLAUDE_LAUNCHER="$FAKE/launch" uv run "$P" start pc-launch --cwd "$FAKE" >/dev/null; sleep 1
has "$(uv run "$P" screen pc-launch)" "launcher=$FAKE/launch" && ok "start runs CLAUDE_LAUNCHER in place of claude and passes it on, so a peer picks its account like cc" || bad "launcher: $(uv run "$P" screen pc-launch)"
uv run "$P" stop pc-launch >/dev/null
PEER_TABS_SOCK="$FAKE/gone.sock" PEERCTL_TABS=1 uv run "$P" start pc-nosock --cwd "$FAKE" >/dev/null; sleep 1
[ "$(wc -l < "$FAKE/open.log" | tr -d ' ')" = 3 ] && ok "start with a dead socket falls back to the URI" || bad "fallback: open.log has $(wc -l < "$FAKE/open.log") lines"
kill $srv 2>/dev/null
uv run "$P" stop pc-tab >/dev/null

# close-tab walks up to the claude process: sh linked as claude stands in; ps names a shebang script by its interpreter, and a copied sh is killed
mkdir "$FAKE/cl" && ln -s /bin/sh "$FAKE/cl/claude"
zsh -c "\"$FAKE/cl/claude\" -c 'uv run \"$P\" close-tab; true'; touch \"$FAKE/survived\"" >/dev/null 2>&1 & zpid=$!; wait $zpid
[ -e "$FAKE/survived" ] && bad "close-tab outside VS Code left the tab's shell running" || ok "close-tab outside VS Code hangs up the tab's shell"
mkdir -p "$FAKE/home/.vscode/extensions/canhdm.peer-tabs-0.2.0"
HOME="$FAKE/home" TERM_PROGRAM=vscode zsh -c "\"$FAKE/cl/claude\" -c 'uv run \"$P\" close-tab; true'; touch \"$FAKE/survived\"" >/dev/null 2>&1 & zpid=$!; wait $zpid
has "$(cat "$FAKE/open.log")" "-g vscode://canhdm.peer-tabs/close?pid=$zpid" && ok "close-tab under VS Code asks peer-tabs to close the tab of the shell" || bad "close-tab open.log: $(cat "$FAKE/open.log")"
[ -e "$FAKE/survived" ] && bad "close-tab left the shell running when the tab stayed open" || ok "close-tab hangs up the shell when the tab stays open"
("$FAKE/cl/claude" -c "uv run \"$P\" close-tab; true" >/dev/null 2>&1 & cpid=$!; wait $cpid; echo $? > "$FAKE/claude.exit") 2>/dev/null; code=$(cat "$FAKE/claude.exit")
[ "$code" = 143 ] && ok "close-tab under a non-shell parent ends only claude" || bad "close-tab with no shell: claude exit $code"
tmux -L "$PEERCTL_SOCKET" new-window -d "uv run \"$P\" close-tab > \"$FAKE/orphan.txt\" 2>&1; echo exit \$? >> \"$FAKE/orphan.txt\""; sleep 2
has "$(cat "$FAKE/orphan.txt")" "no claude process above" && has "$(cat "$FAKE/orphan.txt")" "exit 1" && ok "close-tab with no claude above refuses and kills nothing" || bad "close-tab orphan: $(cat "$FAKE/orphan.txt")"

# sessions reads every account's config dir: a live record in each, a dead pid and a record with no socket are left out
H="$FAKE/acct" && mkdir -p "$H/.claude/sessions" "$H/.claude-work/sessions" "$H/socks" && touch "$H/socks/1.sock" "$H/socks/2.sock" "$H/socks/3.sock"
printf '{"pid":%s,"name":"s-home","status":"idle","cwd":"/w","messagingSocketPath":"%s"}' $$ "$H/socks/1.sock" > "$H/.claude/sessions/1.json"
printf '{"pid":%s,"name":"s-work","status":"busy","cwd":"/w","messagingSocketPath":"%s"}' $$ "$H/socks/2.sock" > "$H/.claude-work/sessions/2.json"
printf '{"pid":999999,"name":"s-dead","messagingSocketPath":"%s"}' "$H/socks/3.sock" > "$H/.claude-work/sessions/3.json"
printf '{"pid":%s,"name":"s-nosock"}' $$ > "$H/.claude-work/sessions/4.json"
printf '{"pid":%s,"name":"s-gonesock","messagingSocketPath":"%s"}' $$ "$H/socks/gone.sock" > "$H/.claude-work/sessions/5.json"
printf '["not a record"]' > "$H/.claude-work/sessions/6.json"
printf '{"pid":"x","name":"s-badpid"}' > "$H/.claude-work/sessions/7.json"
out=$(HOME="$H" CLAUDE_CONFIG_DIR= uv run "$P" sessions)
has "$out" "s-home	.claude	idle	/w	uds:$H/socks/1.sock" && has "$out" "s-work	.claude-work	busy	/w	uds:$H/socks/2.sock" && ok "sessions lists the live sessions of every account with the uds address" || bad "sessions: $out"
has "$out" "s-dead" || has "$out" "s-nosock" || has "$out" "s-gonesock" && bad "sessions listed a dead or socketless record: $out" || ok "sessions leaves out a dead pid, a record with no socket and one whose socket is gone"
[ "$(printf '%s\n' "$out" | grep -c .)" = 2 ] && ok "sessions skips a malformed record and lists the rest" || bad "sessions with malformed records: $out"
[ "$(HOME="$H" CLAUDE_CONFIG_DIR= uv run "$P" sessions s-work)" = "uds:$H/socks/2.sock" ] && ok "sessions <name> prints only its address" || bad "sessions s-work: $(HOME="$H" uv run "$P" sessions s-work)"
HOME="$H" CLAUDE_CONFIG_DIR= uv run "$P" sessions s-gone >/dev/null 2>&1 && bad "sessions on an unknown name exited 0" || ok "sessions on an unknown name exits non-zero"
ln -s "$H/.claude/sessions" "$H/.claude-link" 2>/dev/null; mkdir -p "$H/.claude-shared" && ln -s "$H/.claude/sessions" "$H/.claude-shared/sessions"
[ "$(HOME="$H" CLAUDE_CONFIG_DIR= uv run "$P" sessions | grep -c s-home)" = 1 ] && ok "sessions lists a sessions folder two accounts share once" || bad "sessions listed a shared folder twice"
mkdir -p "$H/.claude-work/projects/-w" && printf '%s\n' '{"type":"assistant","message":{"usage":{"input_tokens":10,"cache_read_input_tokens":90}}}' > "$H/.claude-work/projects/-w/sid-me.jsonl"
has "$(HOME="$H" CLAUDE_CONFIG_DIR= CLAUDE_CODE_SESSION_ID=sid-me uv run "$P" context self 1000)" "100 of 1000 tokens" && ok "context self finds this session's transcript in any account" || bad "context self: $(HOME="$H" CLAUDE_CODE_SESSION_ID=sid-me uv run "$P" context self 1000)"

tmux -L "$PEERCTL_SOCKET" kill-server 2>/dev/null
rm -rf "$FAKE"
exit $fail
