---
type: Finding
---
# What makes a new shell slow

This page is a finding, measured on 2026-12-23 with zsh 5.9: a new terminal, and so a new Claude Code session, sometimes waited seconds for zsh to rebuild its completion cache.

**Cause.** `compinit` keeps one cache, `~/.zcompdump`, for every shell, and rebuilds it when the number of completion files differs from the last shell's. A shell started from an agent session inherits `FPATH` and lists the Homebrew completions folder again, so it counts 999 files where a terminal counts 977. Each switch between a terminal and an agent shell rebuilds the cache.

This table shows the time of a whole shell start:

| Shell start | Median | Slowest |
| --- | --- | --- |
| cache reused | 0.2 to 0.3 s | 0.5 s |
| cache rebuilt | 0.4 to 0.9 s | 10 s |
| no `compinit` | 0.25 s | 0.34 s |

A rebuild that took 2.8 s used 0.5 s of CPU. What it waits on is not known.

**What to do.** Load no completion script that calls `compinit`: an installer such as bun's adds one to `~/.zshrc`. Tab still completes file and command names without it. Where completions are wanted, put `typeset -U fpath` before `compinit`: the counts then match, and no shell rebuilt the cache in the test.
