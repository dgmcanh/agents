---
type: Technical Spec
---
# The self and user parts

This page lists the parts only the `self` workspace or the user scope turns on, and the part no scope turns on: each part's topic, the parts it needs and its entries by group.

The rules that place a piece in a part, and the groups, are in [1-layout.md](1-layout.md). `handbook show <part>` prints a part's entries in full.

## The parts

One block per part, in name order. A group a part brings nothing in is left out.

### `claude-code`

The user's own Claude Code: preferences, the auto mode defaults and the rules on stopping processes, the account launcher and its second config folder, the status line, and the weekly usage alert.

- **Topic**: Claude Code itself
- **On in**: `user`
- **Instructions**: `rules/usage-alert.md`
- **Knowledge**: `docs/claude-code/multi-account.md`; `docs/claude-code/statusline-usage.md`
- **Tools**: program `claude-account`
- **Enforcement**: hook on `SessionStart`: `caffeinate -s -w $PPID >/dev/null 2>&1 &`; hook on `PostToolUse`: `scripts/usage-alert/usage-alert.py`; defaultMode `auto`; auto mode allow: `$defaults`; auto mode allow: `kill` of exact PIDs verified as the agent's own; auto mode soft deny: `$defaults`; auto mode soft deny: `kill` by name or pattern
- **State**: `state/rate-limits.json` and `state/usage-alert/` in the Claude Code config folder
- **In no group**: setting `autoCompactWindow`; setting `awaySummaryEnabled`; setting `effortLevel`; setting `enableWorkflows`; setting `idleCompaction`; setting `model`; setting `modelSettings`; setting `pluginConfigs`; setting `remoteControlAtStartup`; setting `skillOverrides` for `claude-api`, `dataviz`, the `anthropic-skills` plugin's skills; setting `statusLine`; setting `syncClaudeAiSkills`; setting `theme`; setting `tui`; setting `verbose`; setting `voice`; setting `voiceEnabled`; setting `workflowKeywordTriggerEnabled`; shell lines `shell/claude-code.zsh`

### `cloudflare`

The Cloudflare plugin and its marketplace, for bulletin and the Workers, and the allow rule for wrangler.

- **Topic**: Cloudflare
- **On in**: `self`
- **Enforcement**: allow `Bash(wrangler *)`
- **In no group**: marketplace `cloudflare`; plugin `cloudflare@cloudflare`

### `contributing`

Contributing a change: the gate before it is handed in, and for a pull request its description, what follows it, and that a person merges.

- **Topic**: contributing a change
- **On in**: `user`
- **Instructions**: `rules/contributing.md`
- **Knowledge**: `docs/contributing.md`

### `ponytail`

The ponytail plugin, its marketplace, its mode state, and the user rules on how it shares the reply.

- **Topic**: ponytail
- **On in**: `user`
- **Instructions**: `rules/ponytail.md`
- **State**: `~/.claude/ponytail-modes`, the plugin's own folder
- **In no group**: setting `skillOverrides` for the `ponytail` plugin's skills; marketplace `ponytail`; plugin `ponytail@ponytail`

### `python-uv`

Python through uv on the pinned CPython: the python shim first on the PATH, the pin and the ruff config.

- **Topic**: Python
- **On in**: `user`
- **Instructions**: `rules/python-uv.md`
- **Tools**: `bin/`, on the session's `PATH`
- **In no group**: file link `.config/uv/.python-version`; file link `.config/ruff/ruff.toml`

### `rust`

Rust builds that do not fill the disk: the cargo profile, the target cap and the build guards, and the Rust language server from the official plugin marketplace.

- **Topic**: Rust
- **On in**: `self`
- **Needs**: `core`, `python-uv`
- **Knowledge**: skill `rust-builds`
- **Enforcement**: hook on `PreToolUse`: `Bash hooks/cargo-target.py`, a gate; hook on `PreToolUse`: `Bash hooks/rustfmt-guard.py`, a gate; hook on `SessionStart`: `skills/rust-builds/scripts/cap-targets.py`
- **State**: `.workspace/cap-targets.log`
- **In no group**: marketplace `claude-plugins-official`; plugin `rust-analyzer-lsp@claude-plugins-official`; file link `.cargo/config.toml`

### `self-contributing`

Contributing in the self workspace: a change is a commit on main, and a pull request only when one is asked for.

- **Topic**: contributing in the self workspace
- **On in**: `self`
- **Needs**: `contributing`
- **Instructions**: `rules/self-contributing.md`
- **Knowledge**: `docs/contributing.md`

### `self-conventions`

How agents work in the self workspace: commits straight on main, no review status, apps named by what they are; its allow rules, its auto mode environment, and its writing router, doc rules and source trust.

- **Topic**: the self workspace's own conventions
- **On in**: `self`
- **Needs**: `self-git`, `board`, `writing`
- **Instructions**: `rules/self-conventions.md`
- **Knowledge**: skill `writing`; `docs/doc-rules.md`; `docs/source-trust.md`
- **Enforcement**: allow `Bash(/Users/canhdm/workspace/self/.workspace/board/artifacts/monorepo/annotated/*/run-*.sh *)`; allow `Bash(gh *)`; allow `Bash(gh pr merge:*)`; allow `Bash(npx *)`; allow `Bash(pnpm *)`; auto mode environment lines
- **In no group**: file link `.claude/docs/source-trust.md`

### `self-git`

The self workspace's git rules: append-only pushed branches, merges for sync, commits of your own work only.

- **Topic**: git
- **On in**: `self`
- **Needs**: `python-uv`
- **Instructions**: `rules/git.md`

### `tauri`

Tauri desktop apps: the bundle-free build, startup time on macOS, and the Swift language server for their native side.

- **Topic**: Tauri
- **On in**: `self`
- **Needs**: `rust`
- **Knowledge**: skill `tauri-builds`
- **In no group**: plugin `swift-lsp@claude-plugins-official`

### `vscode-integration`

How Claude Code meets VS Code: no extension installed on its own, no automatic connection to the IDE, a terminal tab per peer.

- **Topic**: VS Code
- **On in**: `user`
- **Knowledge**: `docs/peer-tabs.md`
- **Tools**: program `peer-tabs-hook`
- **In no group**: env `CLAUDE_CODE_AUTO_CONNECT_IDE=0`; env `CLAUDE_CODE_IDE_SKIP_AUTO_INSTALL=1`; env `PEERCTL_HOOK=peer-tabs-hook`
