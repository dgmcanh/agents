#!/bin/zsh
# Checks link_shared of claude-account on scratch homes; FAIL lines and exit 1 on any.
L=${0:A:h}/claude-account; fail=0
ok() { print "ok   $1"; }; bad() { print "FAIL $1"; fail=1; }
run() { local H=$1; shift; HOME=$H PATH=$H/bin:$PATH zsh $L "$@" >/dev/null 2>&1; }
home() { local H=$(mktemp -d)/home; mkdir -p $H/.claude/sessions $H/.claude-versicorp/sessions $H/bin; print alteos > $H/.claude-last-account
  printf '#!/bin/sh\necho "${CLAUDE_CONFIG_DIR:-none} $*" > "$HOME/claude-args"\n' > $H/bin/claude; chmod +x $H/bin/claude; print $H; }

H=$(home); V=$H/.claude-versicorp
print old > $H/.claude/sessions/1.json; print dup > $V/sessions/1.json; print v > $V/sessions/2.json
mkdir -p $V/file-history/s1; print f > $V/file-history/s1/a
print hist > $V/history.jsonl; print mine > $H/.claude/CLAUDE.md; print theirs > $V/CLAUDE.md
run $H
[[ -L $V/sessions && -L $V/file-history && -L $V/history.jsonl && -L $V/CLAUDE.md ]] && ok "real entries become links into ~/.claude" || bad "links: $(ls -la $V)"
[[ $(<$H/.claude/sessions/1.json) == old && $(<$H/.claude/sessions/2.json) == v && $(<$H/.claude/file-history/s1/a) == f ]] && ok "a folder merges, ~/.claude wins a clash" || bad "merge"
[[ $(<$H/.claude/history.jsonl) == hist ]] && ok "a file ~/.claude lacks moves into it" || bad "file move"
[[ $(<$H/.claude/CLAUDE.md) == mine ]] && ok "a file ~/.claude has stays as it is" || bad "file clash"
[[ $(cat $V/shared-backups/CLAUDE.md.*) == theirs && $(cat $V/shared-backups/sessions.*/1.json) == dup ]] && ok "every original is kept in shared-backups" || bad "backups: $(ls $V/shared-backups)"
[[ ! -e $V/tasks && ! -e $H/.claude/tasks ]] && ok "an entry missing on both sides is skipped" || bad "missing entry"
before=$(ls -laR $H | md5); print alteos > $H/.claude-last-account; run $H; [[ $(ls -laR $H | md5) == $before ]] && ok "a second run changes nothing" || bad "second run changed the tree"

H=$(home); V=$H/.claude-versicorp; sleep 300 & live=$!
print "{}" > $V/sessions/$live.json; mkdir -p $V/projects/p; run $H
[[ ! -L $V/sessions && ! -L $V/projects ]] && ok "a live session of the account defers the linking" || bad "linked under a live session"
kill $live; print alteos > $H/.claude-last-account; run $H
[[ -L $V/sessions && -L $V/projects ]] && ok "the next start with no live session links" || bad "no link after the session ended"

H=$(home); V=$H/.claude-versicorp; mkdir $V/.link-lock; mkdir -p $V/projects; run $H
[[ ! -L $V/projects ]] && ok "a fresh lock of another start skips the linking" || bad "linked through a held lock"
touch -t 202001010000 $V/.link-lock; print alteos > $H/.claude-last-account; run $H
[[ -L $V/projects && ! -e $V/.link-lock ]] && ok "a stale lock is cleared and the linking runs" || bad "stale lock"

# lims <5h %> <weekly %> [<5h reset in s> <weekly reset in s>]: one rate-limits.json
lims() { local t=$(date +%s); print "{\"five_hour\":$1,\"five_resets_at\":$((t+${3:-3600})),\"seven_day\":$2,\"seven_resets_at\":$((t+${4:-86400}))}"; }
# pick <alteos json> <versicorp json>: the account picked when versicorp is next in turn; an empty json leaves no state file
pick() { local H=$(home); mkdir -p $H/.claude/state $H/.claude-versicorp/state
  [[ -n $1 ]] && print $1 > $H/.claude/state/rate-limits.json; [[ -n $2 ]] && print $2 > $H/.claude-versicorp/state/rate-limits.json
  run $H; print $(<$H/.claude-last-account); }
[[ $(pick "$(lims 0 10)" "$(lims 0 94)") == versicorp ]] && ok "the next account under the safe weekly margin is picked" || bad "94% weekly skipped"
[[ $(pick "$(lims 0 10)" "$(lims 0 95)") == alteos ]] && ok "the next account at the safe weekly margin is skipped" || bad "95% weekly picked"
[[ $(pick "$(lims 0 10)" "$(lims 0 98)") == alteos ]] && ok "an account at 98% weekly is skipped" || bad "98% weekly picked"
[[ $(pick "$(lims 0 10)" "$(lims 0 98 3600 -60)") == versicorp ]] && ok "a weekly window already reset does not count" || bad "reset window counted"
[[ $(pick "$(lims 0 10)" "") == versicorp ]] && ok "an account with no state file counts as free" || bad "no state file skipped"
[[ $(pick "" "$(lims 0 98)") == alteos ]] && ok "a full account skips to one with no state file" || bad "no state file not preferred"
# both red: the one with more sessions left wins, 5h and weekly weighed by what a session costs in each
[[ $(pick "$(lims 0 97)" "$(lims 0 96)") == versicorp ]] && ok "both red on weekly, the less used one is picked" || bad "both weekly red"
[[ $(pick "$(lims 85 10)" "$(lims 0 96)") == versicorp ]] && ok "96% weekly (3 sessions) beats 85% of 5h (under 1)" || bad "5h % weighed as weekly %"
[[ $(pick "$(lims 0 96)" "$(lims 80 10)") == alteos ]] && ok "80% of 5h (under 1 session) loses to 96% weekly" || bad "5h red kept over weekly red"
# both blocked: the one that frees up sooner wins
[[ $(pick "$(lims 100 10 600)" "$(lims 0 100 3600 172800)") == alteos ]] && ok "both blocked, the 5h block freeing in 10 min beats the weekly one" || bad "both blocked, slower one picked"
[[ $(pick "$(lims 0 100 3600 172800)" "$(lims 100 10 600)") == versicorp ]] && ok "both blocked, the next one frees sooner and stays" || bad "both blocked, switched to slower one"
[[ $(pick "$(lims 100 10 600)" "$(lims 0 96)") == versicorp ]] && ok "a red account with room beats a blocked one" || bad "blocked one picked over red"
# an account name as the first argument pins that account; claude gets the rest
H=$(home); print versicorp > $H/.claude-last-account; run $H versicorp -p hi
[[ $(<$H/claude-args) == "$H/.claude-versicorp -p hi" && $(<$H/.claude-last-account) == versicorp ]] && ok "versicorp named, out of turn, starts on versicorp" || bad "pin versicorp: $(<$H/claude-args)"
H=$(home); mkdir -p $H/.claude/state; lims 100 10 > $H/.claude/state/rate-limits.json; print versicorp > $H/.claude-last-account; run $H alteos
[[ $(<$H/claude-args) == "none " ]] && ok "alteos named starts on alteos even when full" || bad "pin alteos: $(<$H/claude-args)"
H=$(home); run $H hello
[[ $(<$H/claude-args) == "$H/.claude-versicorp hello" ]] && ok "any other first argument goes to claude, the turn picks" || bad "pass-through: $(<$H/claude-args)"
# disable <account> <time> keeps the turn off it until then; enable ends it early; a pin still starts it
H=$(home); run $H disable versicorp "$(date -v+1d '+%Y-%m-%d %H:%M')"; run $H
[[ $(<$H/.claude-last-account) == alteos && $(<$H/claude-args) == "none " ]] && ok "a disabled account is skipped by the turn" || bad "disabled picked: $(<$H/claude-args)"
mkdir -p $H/.claude/state; lims 100 10 > $H/.claude/state/rate-limits.json; print alteos > $H/.claude-last-account; run $H
[[ $(<$H/.claude-last-account) == alteos ]] && ok "a disabled account loses even to a full one" || bad "disabled beat full"
run $H versicorp; [[ $(<$H/.claude-last-account) == versicorp ]] && ok "a disabled account named as a pin still starts" || bad "pin of a disabled account"
run $H enable versicorp; print alteos > $H/.claude-last-account; rm $H/.claude/state/rate-limits.json; run $H
[[ $(<$H/.claude-last-account) == versicorp ]] && ok "enable puts the account back in turn" || bad "enable"
H=$(home); print $(( $(date +%s) - 60 )) > $H/.claude-versicorp/disabled-until; run $H
[[ $(<$H/.claude-last-account) == versicorp ]] && ok "a disable that has passed no longer counts" || bad "expired disable counted"
H=$(home); print $(( $(date +%s) + 600 )) | tee $H/.claude-versicorp/disabled-until > $H/.claude/disabled-until; run $H
[[ $(<$H/.claude-last-account) == versicorp ]] && ok "both disabled, the turn picks as before" || bad "both disabled"
H=$(home); HOME=$H zsh $L disable versicorp "tomorrow 8pm" 2>/dev/null; [[ $? == 2 && ! -e $H/.claude-versicorp/disabled-until ]] && ok "a time not in YYYY-MM-DD HH:MM is refused" || bad "bad time accepted"
exit $fail
