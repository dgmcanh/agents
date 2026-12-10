---
type: Finding
---
# The Bash tool runs zsh

This page is a finding: on this machine the Bash tool of Claude Code runs each command line in zsh. Some zsh rules turn a command written for `sh` or `bash` into a different command. Each row below was met in a session on 2026-11-04 and checked again in zsh.

Since 2026-11-04 a line in `~/.zshrc` turns the word-split and glob rules off for agent shells: `[[ -n $CLAUDECODE ]] && setopt SH_WORD_SPLIT NO_NOMATCH`. Claude Code sets `CLAUDECODE=1`, so its shells behave like `bash` in those rows. This was checked on 2026-11-05 in a new session: `a="x y z"; for i in $a` printed `[x]`, `[y]` and `[z]` on separate lines, and an unmatched glob reached `ls` unchanged. Your own terminal keeps the zsh defaults. The modifier row still applies.

| Command line | What zsh does | Write instead |
| --- | --- | --- |
| `git show "$first:serverless/schedule/package.json"` | Runs `git show aaf0ff739ess/schedule/package.json`: `:s` after a variable name is the substitute modifier, inside double quotes too. `:h`, `:t`, `:r`, `:e` and `:u` are modifiers as well (`x=/a/b.c` gives `$x:h` `/a`, `$x:t` `b.c`, `$x:u` `/A/B.C`). | `"${first}:serverless/schedule/package.json"` |
| `p="services-monorepo 3690"; pr-threads.py list $p` | Without the `~/.zshrc` line, zsh passes `services-monorepo 3690` as one argument, because it does not split an unquoted `$p` on spaces. The script printed its usage and exited 2. | Nothing with the line in place. Without it, pass the arguments one by one, or split on purpose with `${=p}` |
| `grep -rln foo /path --include=*.md` | Without the `~/.zshrc` line, zsh fails with `no matches found: --include=*.md` and runs nothing, because it refuses an unquoted glob that matches no file. | Quote the pattern either way: `--include='*.md'` |

A script file with a `#!/bin/sh` or `#!/bin/bash` line runs in that shell and keeps that shell's rules. Only the command line the Bash tool sends is zsh.
