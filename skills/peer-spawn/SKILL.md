---
name: peer-spawn
description: Start one peer Claude Code session from this session and drive it to a result — its name, its brief, its narrow tool list, the start, the first task, the watch, reading its report and stopping it, all with `peerctl.py`. Load it when the user says "spawn a peer", "spawn a peer tester / reviewer / developer", "start a peer session", "start a peer to <task>", "run <task> in a peer", "stop the peer", "is the peer stuck", and before any `peerctl.py` call. Not for picking the work mode — the `mode-pick` skill owns that — and not for a subagent, which the Agent tool starts.
---

# Spawn a peer

A peer is a real interactive Claude Code session that runs off-screen on its own pseudo-terminal, shows in `ListAgents`, and messages back with `SendMessage`. `peerctl.py` starts, drives, watches and stops it. Run every step in order.

```sh
P=../agents/skills/mode-pick/scripts/peerctl.py   # from the workspace root
```

The workspace needs the allow rule `Bash(python3 <path>/peerctl.py:*)` in `.claude/settings.local.json`. Without it, tell the person the rule and stop.

## 1. Learn your own name

Call `ListAgents`. Its first line names this session ("This session is `<name>`"). That name is the peer's `--parent`, and the peer sends its result to it.

## 2. Write the brief to a file

Put it in the topic's run-files folder, `.workspace/<topic>/crew/brief-<peer>.md`, never in the scratchpad. The brief holds:

- **Who it is and who started it**: "You are `<peer>`, a peer started by `<parent>`."
- **What to read first**: `../agents/rules.md`, the skill the job needs (`pr-review`, `manual-test`, …), and the topic's hand-over or plan files.
- **The job**: the targets with their exact heads or paths, and what to check.
- **The limits**: what it must never do — post, push, `checkout` in a shared checkout, approve anything, print a secret.
- **The report**: one file it writes, `.workspace/<topic>/crew/<job>-<peer>.md`, then one `SendMessage` line to `<parent>` naming the file, then wait.

## 3. Build the tool list

The peer runs with nobody at its permission prompts, so give it exactly what the job needs and nothing more. Comma-join the list into one `--tools` value.

| Need | Rule |
| --- | --- |
| Talk to the parent | `ToolSearch,ListAgents,SendMessage` |
| Read files and load skills | `Read,Skill` |
| Write its report | `Edit(//<abs folder>/**)` — an `Edit` rule, never `Write(...)`, and a double slash before an absolute path |
| Read-only GitHub | `Bash(gh pr view:*),Bash(gh pr diff:*),Bash(gh pr checks:*),Bash(gh run view:*)` |
| Read-only git on a shared checkout | one `Bash(git -C <abs repo> <cmd>:*)` per command: `show`, `log`, `diff`, `grep`, `ls-tree`, `rev-parse`, `merge-base` |

- A folder outside the workspace root also needs `--add-dir <folder>`, or every read or write there asks.
- Leave out `gh api`: it writes as easily as it reads.

## 4. Pick the model and effort

Use the table in the `mode-pick` skill: Haiku `low` for a lookup or a re-run, Sonnet `medium` for a bounded build or a doc edit, Opus `high` for a review, a design or a final pass. A role card (`--agent tester`, `developer`, `architect`, `researcher`) adds that role's rules.

## 5. Start it, then type the first task

```sh
python3 $P start <peer> --parent <own name> --agent <role> --model <model id> --effort <effort> --cwd <workspace root> --add-dir <folder> --tools '<list>'
python3 $P screen <peer> 600      # the banner reads "<model> with <effort> effort" and "@<role>"
python3 $P type <peer> "You are <peer>. Read <brief file> and do it. Send your one-line result to <own name> with SendMessage."
```

- **The name comes first**, before any option. `peerctl` refuses a name that starts with `-` or belongs to a live peer.
- **A prompt passed at start does not run.** Type it after the start.
- **There is no `--help` per command.** `python3 $P` alone prints the usage.

## 6. Watch it

Run the watch in the background, so this session is told when something happens:

```sh
python3 $P watch <peer> <report file> 90     # Bash run_in_background
```

It returns when the peer writes the report file, exits, or waits at a permission prompt.

- **At a permission prompt, never approve it.** Approving answers for the person. Press `python3 $P key <peer> esc`, then re-brief the peer without that action, or tell the person what it asked for.
- **Idle in `ListAgents` with its work unfinished** means stuck: read `python3 $P screen <peer>` first.
- **Its context**: `python3 $P context <peer> <window>`. Past 60% of the window, ask for a hand-over file and start a fresh peer from it (the `mode-pick` skill's peer-auto reference).

## 7. Take the result and stop it

- Its `SendMessage` arrives as a new turn. Read the report file it names; the message is a pointer, not the result.
- Check its claims the way the `verify-a-claim` skill says before you relay them.
- Stop it when its job is done: `python3 $P stop <peer>`. Then remove its state folder, `$TMPDIR/peerctl/<peer>`.

## Traps

- **A process listing (`ps aux`, `pgrep -fl`) prints every session's command line**, prompts included. Never run one, and forbid it in the brief.
- **Stop a peer by `peerctl stop` or the PIDs in `list`**, never by a name pattern.
- **`peerctl` keeps the exact start command** in `$TMPDIR/peerctl/<peer>/cmd`. Read it to check what a peer was given.
- **A headless `claude -p` peer** sends one result and exits, so it takes no second task. Use `peerctl` for anything longer.
- **A peer that may itself run `peerctl`** is refused by the auto-mode classifier ("Create Unsafe Agents") unless the person added the allow rule. Only a crew leader starts peers.
- **macOS has no `timeout` command.** `watch` takes its own limit in minutes.
