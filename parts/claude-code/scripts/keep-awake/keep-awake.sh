#!/bin/sh
# UserPromptSubmit hook: keeps the Mac awake on AC power while any Claude Code session works, background jobs included.
hold() { caffeinate -s -t 150 >/dev/null 2>&1 & } # outlasts two laps, so one failed read lets nothing sleep
if [ "$1" != watch ]; then
  trap '' HUP
  hold
  # one watcher per account, since an account lists only its own background sessions
  lockf -k -s -t 5 "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/keep-awake.lock" sh "$0" watch >/dev/null 2>&1 &
  exit 0
fi
state=
while [ "$state" != none ]; do
  sleep 60
  # a dead background session stays listed, with no pid; a headless run has no status and no state
  state=$(claude agents --json | jq -r 'map(select(.pid)) | if . == [] then "none"
    elif any(.[]; .status == "busy" or .state == "working" or (.status // .state) == null) then "working"
    else "idle" end')
  if [ "$state" = working ]; then hold; fi
done
