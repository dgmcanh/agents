---
type: Finding
---
# The Bash tool runs zsh

This page is a finding: on this machine the Bash tool of Claude Code runs each command line in zsh, and three zsh rules turn a command written for `sh` or `bash` into a different command. Each row below was met in a session on 2026-11-04 and checked again in zsh.

| Command line | What zsh does | Write instead |
| --- | --- | --- |
| `p="services-monorepo 3690"; pr-threads.sh list $p` | Passes `services-monorepo 3690` as one argument: zsh does not split an unquoted `$p` on spaces. The script printed its usage and exited 2. | Pass the arguments one by one, or split on purpose with `${=p}` |
| `git show "$first:serverless/schedule/package.json"` | Runs `git show aaf0ff739ess/schedule/package.json`: `:s` after a variable name is the substitute modifier, inside double quotes too. `:h`, `:t`, `:r`, `:e` and `:u` are modifiers as well (`x=/a/b.c` gives `$x:h` `/a`, `$x:t` `b.c`, `$x:u` `/A/B.C`). | `"${first}:serverless/schedule/package.json"` |
| `grep -rln foo /path --include=*.md` | Fails with `no matches found: --include=*.md` and runs nothing: zsh refuses an unquoted glob that matches no file. | Quote the pattern: `--include='*.md'` |

A script file with a `#!/bin/sh` or `#!/bin/bash` line runs in that shell and keeps that shell's rules. Only the command line the Bash tool sends is zsh.
