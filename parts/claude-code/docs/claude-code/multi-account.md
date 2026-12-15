# Several Claude accounts on one machine

Each Claude account runs on its own config dir: `~/.claude` for the default account, `~/.claude-<account>` for each other one, picked by `CLAUDE_CONFIG_DIR`. The launcher `scripts/claude-account/claude-account` picks the account per session (`peer-sessions.md`, "Which Claude account a peer runs on"). Before it starts `claude`, it links the shared entries of the other account's dir to `~/.claude`.

## Set it up on a machine

```sh
handbook --user on accounts && handbook --user apply
```

The `claude-code` part links `claude-account` into `~/.local/bin`, and its `shell/claude-code.zsh` sets `CLAUDE_LAUNCHER` and `cc`, so `cc` and peerctl start `claude` through the launcher. The shell lines take effect once `~/.zshrc` sources `~/.handbook/shell.zsh`; `handbook check` names that line when it is missing.

`cc ab1` or `cc alteos` starts on that account, full or not; with no name, the launcher takes the next account in turn. The rest of the line goes to `claude`.

**Disable an account for a while** with `claude-account disable <account> 'YYYY-MM-DD HH:MM'`, local time. The turn then skips it until that time, even when the other account is full; a pin by name still starts it. `claude-account enable <account>` ends it early. The time lives in `<config dir>/disabled-until` as an epoch. A request in words, such as "disable ab1 until tomorrow 8pm", becomes that command with the date worked out.

Sign in once per account: `cc` starts the next account in turn, and `/login` there signs it in. Each account then signs in to every OAuth MCP server on its own, through `/mcp`. A new account takes its MCP servers from the default account's `~/.claude.json`, never from another account's, which can lack one: add each with `CLAUDE_CONFIG_DIR=<config dir> claude mcp add-json --scope user <name> '<entry>'`, then diff the `mcpServers` keys of both files. `uv run scripts/claude-account/test_claude_account.py` checks the linking on scratch home folders.

## How sessions on different accounts find each other

- **Every session writes a record to `<config dir>/sessions/<pid>.json`**, with its name, status and `messagingSocketPath`, a socket under `/tmp/cc-socks/`. That folder is one for the whole machine, whichever account runs the session.
- **`ListAgents` reads only the `sessions/` folder of its own config dir.** With `sessions/` linked to `~/.claude/sessions`, it lists the sessions of every account, and `SendMessage` reaches each one by its bare name.
- **`SendMessage` to `uds:/tmp/cc-socks/<pid>.sock` reaches a session on any account**, linked or not, and the reply comes back the same way. `peerctl sessions` prints that address for every session it finds in any `~/.claude*/sessions`.

## What each account shares

The table below shows which entries every account shares with `~/.claude` and which stay per account.

| Entry | Shared | Why |
| --- | --- | --- |
| `projects/` (transcripts and memory), `settings.json`, `CLAUDE.md`, `rules/`, `skills/`, `commands/`, `plugins/`, `teams/`, `history.jsonl`, `ide/`, `statusline-command.sh`, `dev-mods/`, `ponytail-modes/`, `.ponytail-active`, `.ponytail-band` | yes | One setup, one memory and one history for every session, whichever account runs it |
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
