# Claude Code: bash-style word splitting and unmatched globs for agent commands
[[ -n $CLAUDECODE ]] && setopt SH_WORD_SPLIT NO_NOMATCH
# cc and every session a peer tool starts pick the Claude account through claude-account
export CLAUDE_LAUNCHER=~/.local/bin/claude-account
export CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG=1
# a session that stopped at a usage limit and then exits resumes on the account the launcher picks now
cc() {
  local -a a m; [[ $1 == (alteos|ab1) ]] && { a=($1); shift; }; [[ $1 == 4 ]] && { shift; m=(--model claude-opus-4-8); }
  local t=$(uuidgen) f h rc
  f=~/.claude/handoff/$t
  rm -f ~/.claude/handoff/*(N.mh+24)
  CC_HANDOFF=$t $CLAUDE_LAUNCHER $a $m "$@"; rc=$?
  # each hop needs another limit and another /exit; a limit already reset means the session recovered
  while [[ -f $f ]]; do
    h=(${=$(<$f)}); rm -f $f
    (( ${h[2]:-0} > $(date +%s) )) || break
    CC_HANDOFF=$t $CLAUDE_LAUNCHER $m --resume ${h[1]}; rc=$?
  done
  return $rc
}
