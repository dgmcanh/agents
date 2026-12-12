# Claude Code: bash-style word splitting and unmatched globs for agent commands
[[ -n $CLAUDECODE ]] && setopt SH_WORD_SPLIT NO_NOMATCH
# cc and every peer or rebirth peerctl starts pick the Claude account through claude-account
export CLAUDE_LAUNCHER=~/.local/bin/claude-account
cc() { local -a a m; [[ $1 == (alteos|ab1) ]] && { a=($1); shift; }; [[ $1 == 4 ]] && { shift; m=(--model claude-opus-4-8); }; $CLAUDE_LAUNCHER $a $m "$@"; }
