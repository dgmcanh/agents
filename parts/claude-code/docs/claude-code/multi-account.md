# Several Claude accounts on one machine

Each Claude account runs on its own config dir: `~/.claude` for the default account, `~/.claude-<account>` for each other one, picked by `CLAUDE_CONFIG_DIR`. The launcher `scripts/claude-account/claude-account` picks the account per session (`peer-sessions.md`, "Which Claude account a peer runs on"). Before it starts `claude`, it links the shared entries of the other account's dir to `~/.claude`.

## Set it up on a machine

```sh
handbook --user on accounts && handbook --user apply
```

The `claude-code` part links `claude-account` into `~/.local/bin`, and its `shell/claude-code.zsh` sets `CLAUDE_LAUNCHER` and `cc`, so `cc` and any tool that starts a session through `CLAUDE_LAUNCHER` start `claude` through the launcher. The shell lines take effect once `~/.zshrc` sources `~/.handbook/shell.zsh`; `handbook check` names that line when it is missing.

`cc ab1` or `cc alteos` starts on that account, full or not; with no name, the launcher picks one by the rule below. The rest of the line goes to `claude`.

## Which account the launcher picks

The goal is to use up each account's limits before they reset, and to keep working when one account's 5-hour window is full. The launcher reads each account's last seen limits from `<config dir>/state/rate-limits.json`, which the status line writes. A window past its reset counts as unused.

- **An account has room** when its week is under 95% and its 5-hour window has room for one more session. A session counts as 22% of the 5-hour window. The launcher adds 22% for each live session it started on that account in the last 30 minutes, since those sessions do not show in the limits yet. That spreads a burst of peers over the accounts.
- **Among the accounts with room, the one whose week resets first goes first**, however little it has left. The status line's forecast spends the accounts in the same order (`statusline-usage.md`, "How the forecast works"). An account not seen since its reset goes by its next one, 7 days on. A replay of a month of use on 2026-12-22 left as much unused as picking by the headroom lost per hour, and this order does not flip on a near-tie.
- **When no account has room**, the launcher takes the one with more sessions left, or the one that frees sooner.
- **Each start writes `<config dir>/launched/<pid>`**, the claude process, since the launcher execs into it. The launcher deletes the record of a session that has ended at the next pick.

**Disable an account for a while** with `claude-account disable <account> 'YYYY-MM-DD HH:MM'`, local time. The pick then skips it until that time, even when the other account is full; a pin by name still starts it. `claude-account enable <account>` ends it early. The time lives in `<config dir>/disabled-until` as an epoch. A request in words, such as "disable ab1 until tomorrow 8pm", becomes that command with the date worked out.

## When a session hits a usage limit

Claude Code cannot change the account of a running session, so the session restarts on the other account with `--resume`. It keeps its session id and its conversation. The accounts are seats in the same organization, so Claude Code shows no "another account" prompt. This was checked on 2.1.352 (`claude -p --resume` under the other config dir).

- **To move a session before or at its limit, ask it to "rebirth to <account>"**, or type `! peerctl rebirth <account>` at its prompt once the limit has stopped it. `peerctl rebirth` waits for the turn to end, then restarts the session, which carries on by itself. A peer restarts in its own window. For a session `cc` started, it writes the handoff file below with the account, the model and a prompt, and ends `claude`; `cc` then resumes the session. A terminal opened before this version of `cc` loaded resumes on the launcher's pick and waits for `continue`. In any other session it only prints the command to run by hand.
- **To resume by hand, give the whole session id**: `cc <account> --resume <id>` opens a session of either account, and an id cut short finds nothing. `/resume` inside a new session lists them all.
- **The `StopFailure` hook on `rate_limit`** (`scripts/limit-handoff/limit-handoff.py`) runs when a turn ends on a plan limit. It writes the time the limit resets to `<config dir>/state/limit-until`, and the launcher gives that account no room until then. A "5-hour limit" or "session limit" lasts to the 5-hour reset. A weekly or model limit (Opus, Sonnet) lasts to the weekly reset. A later, shorter limit never shortens a block already in place. The block has its own file because the status line rewrites `rate-limits.json` on every render, and a model limit never shows there. A plain 429 throttle changes nothing, unless the limits already show a full window.
- **A session `cc` started carries on by itself after `/exit`.** `cc` passes `CC_HANDOFF=<token>`, and the hook writes the session id and the reset time to `~/.claude/handoff/<token>`. Once `claude` exits, `cc` resumes that session on the account the launcher picks then, as long as the limit has not reset yet, and for 5 hours at most. A session that waited out its limit and exits later just ends. A session that got past a model limit by switching model, and exits within those 5 hours, is still resumed on the other account. The pin and the other arguments are dropped. Type `continue` to resume the task. Each further hop needs another limit and another `/exit`. A tool that starts a peer from that session unsets `CC_HANDOFF`, so the peer never gets the token. In the VS Code extension the switch makes a copy of the session instead (anthropics/claude-code#117760), so the carry-over is for terminal sessions.
- **Unconfirmed until a real limit hits:** whether `StopFailure` fires when an interactive turn stops at a plan limit and the auto-continue wait starts, and whether `! peerctl rebirth` sees that session as idle.

Sign in once per account: `cc` starts the account the launcher picks, `cc <account>` a given one, and `/login` there signs it in. Each account then signs in to every OAuth MCP server on its own, through `/mcp`. A new account takes its MCP servers from the default account's `~/.claude.json`, never from another account's, which can lack one: add each with `CLAUDE_CONFIG_DIR=<config dir> claude mcp add-json --scope user <name> '<entry>'`, then diff the `mcpServers` keys of both files. `uv run scripts/claude-account/test_claude_account.py` checks the linking on scratch home folders.

## How sessions on different accounts find each other

- **Every session writes a record to `<config dir>/sessions/<pid>.json`**, with its name, status and `messagingSocketPath`, a socket under `/tmp/cc-socks/`. That folder is one for the whole machine, whichever account runs the session.
- **`ListAgents` reads only the `sessions/` folder of its own config dir.** With `sessions/` linked to `~/.claude/sessions`, it lists the sessions of every account, and `SendMessage` reaches each one by its bare name.
- **`SendMessage` to `uds:/tmp/cc-socks/<pid>.sock` reaches a session on any account**, linked or not, and the reply comes back the same way; every `~/.claude*/sessions` folder lists the sessions it holds.

## What each account shares

The table below shows which entries every account shares with `~/.claude` and which stay per account.

| Entry | Shared | Why |
| --- | --- | --- |
| `projects/` (transcripts and memory), `settings.json`, `CLAUDE.md`, `rules/`, `skills/`, `commands/`, `plugins/`, `teams/`, `history.jsonl`, `ide/`, `statusline-command.sh`, `dev-mods/`, and each entry a part's `account-shared.toml` in the Handbook store names | yes | One setup, one memory and one history for every session, whichever account runs it |
| `sessions/` | yes | `ListAgents` lists the sessions of this folder, so a session messages a session on another account by its name |
| `file-history/`, `tasks/`, `paste-cache/`, `session-env/` | yes | Keyed by session id or content hash; a session resumed on another account keeps its rewind points, its task list and its pasted text |
| `.claude.json` | no | Holds the sign-in; its MCP servers and per-project settings are kept the same by hand |
| `state/`, `policy-limits.json`, `remote-settings.json`, `cache/`, `mcp-needs-auth-cache.json`, `backups/` | no | Per account: rate limits, org policy, caches |
| `daemon/`, `jobs/` | no | Background sessions run on the account that started them |
| MCP sign-ins | no | Each account signs in to an OAuth MCP server (`/mcp`) on its own |

**Linking an entry that is already a real file or folder.** The launcher moves it to `<config dir>/shared-backups/<entry>.<epoch>` and puts the link in its place. When `~/.claude` lacks the entry, the moved copy goes there. When both are folders, the content merges into `~/.claude`, where the existing file wins a clash. Nothing is deleted. The folder is not `backups/`, which Claude Code uses for its own files.

**The launcher links only when no session of that account runs**, since a running session keeps writing into the real folders. While one runs, it starts `claude` with the folders as they are and links on a later start. A lock folder, `<config dir>/.link-lock`, keeps two starts from linking at once.

## Turn an MCP server off for one workspace

**Add its name to `projects["<workspace path>"].disabledMcpServers` in the account's `.claude.json`**, the list `/mcp` writes when a server is disabled there. The list is keyed by the folder a session starts in, so every other workspace keeps the server. A session reads it at start.

- **Each account has its own list**, so make the same change in every account's `.claude.json`.
- **Use the name that account's `claude mcp list` prints.** The same claude.ai connector can carry another name on another account: `claude.ai Atlassian` on one, `claude.ai Atlassian MCP` on the other.
- **Check it with `claude mcp list` from each workspace**, once per account (`CLAUDE_CONFIG_DIR` picks it). A disabled server shows `Disabled for this project`.
