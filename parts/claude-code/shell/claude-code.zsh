# Claude Code: bash-style word splitting and unmatched globs for agent commands
[[ -n $CLAUDECODE ]] && setopt SH_WORD_SPLIT NO_NOMATCH
# cc and every session a peer tool starts pick the Claude account through claude-account
export CLAUDE_LAUNCHER=~/.local/bin/claude-account CLAUDE_ACCOUNTS="alteos ab1"
export CLAUDE_CODE_DISABLE_ACCOUNT_DIALOG=1
# a session that stopped at a usage limit and then exits, or that ran `peerctl rebirth`, resumes on another account
cc() {
  local -a a m; [[ $1 == (alteos|ab1) ]] && { a=($1); shift; }; [[ $1 == 4 ]] && { shift; m=(--model claude-opus-4-8); }
  local t=$(uuidgen) f h s rc
  f=~/.claude/handoff/$t
  rm -f ~/.claude/handoff/*(N.mh+24)
  CC_HANDOFF=$t $CLAUDE_LAUNCHER $a $m "$@"; rc=$?
  # the file: session id and the time it lapses; from `peerctl rebirth` also an account, or an empty line, then claude's arguments
  while [[ -f $f ]]; do
    h=("${(@f)$(<$f)}"); s=(${=h[1]}); rm -f $f
    (( ${s[2]:-0} > $(date +%s) )) || break
    CC_HANDOFF=$t $CLAUDE_LAUNCHER ${=h[2]} $m --resume $s[1] "${(@)h[3,-1]}"; rc=$?
  done
  return $rc
}
