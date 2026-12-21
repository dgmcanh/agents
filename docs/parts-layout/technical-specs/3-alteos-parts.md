---
type: Technical Spec
---
# The Alteos parts

This page lists the parts only the `alteos` workspace turns on: each part's topic, the parts it needs and its entries by group.

The rules that place a piece in a part, and the groups, are in [1-layout.md](1-layout.md). `handbook show <part>` prints a part's entries in full.

## The parts

One block per part, in name order. A group a part brings nothing in is left out.

### `alteos-contributing`

Contributing at Alteos: a team repo change as a pull request, how many, create, land, notify, review, watch, that a person merges, and the repo guard.

- **Topic**: contributing at Alteos
- **On in**: `alteos`
- **Needs**: `jira`, `contributing`, `alteos-git`, `repos-sync`, `okf`
- **Instructions**: `rules/alteos-contributing.md`
- **Knowledge**: skill `pr-create`; skill `pr-land`; skill `pr-notify`; skill `pr-review`; skill `pr-watch`; `docs/contributing.md`; `docs/pr-watch`; `docs/claude-code/ship-and-steward.md`
- **Enforcement**: hook on `PreToolUse`: `Bash hooks/repo-guard.py`, a gate; ask `Bash(gh pr create *)`; ask `Bash(gh stack submit *)`; auto mode allow: the `pr-notify` Jira comment, transition and Slack message

### `alteos-conventions`

How agents work in the Alteos workspace: the source checkouts, commits, drafts, scratch, the platform's repo rules, the workspace's session settings and its auto mode environment, Poetry in the Alteos Python repos with the agent-python topic, and Alteos's manual-test router over the shared runbook.

- **Topic**: the Alteos workspace's own conventions
- **On in**: `alteos`
- **Needs**: `alteos-git`, `python-uv`, `testing`
- **Instructions**: `rules/alteos-conventions.md`; `rules/billing-service.md`; `rules/source-repos.md`
- **Knowledge**: skill `manual-test`; `docs/python`
- **Enforcement**: hook on `Notification`: `afplay /System/Library/Sounds/Glass.aiff 2>/dev/null || true`; allow `Bash(xargs grep:*)`; allow `WebFetch(domain:github.com)`; allow `Bash(poetry env *)`; allow `Bash(poetry install *)`; allow `Bash(poetry run *)`; auto mode environment lines
- **In no group**: env `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=0`; setting `enableArtifact`; setting `skillOverrides` for `design`, `remove-project`, `tauri-builds`, the `postman` plugin's skills; setting `spinnerTipsEnabled`

### `alteos-git`

The Alteos workspace's git rules: append-only pushed branches, merges for sync, commits of your own work only, and the guard that refuses a pull request merge, --no-verify, a bare stash pop and a commit line that is not Conventional Commits.

- **Topic**: git
- **On in**: `alteos`
- **Needs**: `python-uv`
- **Instructions**: `rules/git.md`
- **Enforcement**: hook on `PreToolUse`: `Bash hooks/git-guard.py`, a gate

### `alteos-writing`

Alteos's writing router, doc rules, source trust and the writing-rules hook.

- **Topic**: writing
- **On in**: `alteos`
- **Needs**: `writing`
- **Instructions**: `rules/alteos-writing.md`
- **Knowledge**: skill `writing`; `docs/doc-rules.md`; `docs/source-trust.md`; `docs/artifact-style.md`
- **Enforcement**: hook on `PreToolUse`: `Edit|MultiEdit|Write|Read hooks/writing-rules.py`, a gate
- **In no group**: file link `.claude/docs/source-trust.md`

### `aws`

AWS and EKS, reads only, the SSO sign-in, and terraform through Atlantis.

- **Topic**: AWS, EKS and terraform
- **On in**: `alteos`
- **Instructions**: `rules/aws.md`
- **Knowledge**: skill `aws`; skill `aws-login`; skill `aws-logout`; skill `eks-kubectl`
- **Enforcement**: deny `Bash(terraform apply *)`; deny `Bash(terraform apply:*)`; auto mode soft deny: a `kubectl` write against the `prod` EKS context

### `ci-triage`

Reading a failed CI run and saying why.

- **Topic**: CI runs
- **On in**: `alteos`
- **Knowledge**: skill `ci-triage`
- **Enforcement**: allow `Bash(gh run list *)`; allow `Bash(gh run view *)`; allow `Bash(gh run watch *)`

### `confluence`

Publishing a doc to Confluence, with its images and diagrams.

- **Topic**: Confluence
- **On in**: `alteos`
- **Needs**: `writing`
- **Knowledge**: skill `confluence-write`; `docs/atlassian-image-upload.md`

### `dave-ai`

Verdicts on the findings and fix pull requests Dave AI raises in the self-improving channel, and how a change to bench/dave-ai ships.

- **Topic**: Dave AI
- **On in**: `alteos`
- **Instructions**: `rules/dave-ai.md`
- **Knowledge**: skill `dave-improving-verify`

### `digests`

The sandbox and self digests of work done, and the TMetric MCP server the self digest logs time through; its headersHelper reads the token from the login keychain item TMETRIC_API_TOKEN.

- **Topic**: digests of work done
- **On in**: `alteos`
- **Knowledge**: skill `sbox-digest`; skill `self-digest`; slash command `/my-ai-stats`
- **Tools**: MCP server `tmetric`
- **State**: `.workspace/sbox-digest/last-run.md`

### `firefighting`

Alert triage and the firefighting pass, with the Datadog MCP server of each Alteos organisation and its sign-in.

- **Topic**: production alerts
- **On in**: `alteos`
- **Knowledge**: skill `firefighting`; `docs/datadog-mcp-sign-in.md`
- **Tools**: MCP server `datadog-dev`; MCP server `datadog-stage`; MCP server `datadog-prod`

### `jira`

Jira: read a ticket, write one, pick one; Rovo denied.

- **Topic**: Jira
- **On in**: `alteos`
- **Instructions**: `rules/jira.md`
- **Knowledge**: skill `jira-read`; skill `jira-write`; skill `jira-pick`
- **Enforcement**: deny `mcp__claude_ai_Atlassian_Rovo`; auto mode allow: a `DPT` issue with a parent epic, created for a pull request or on the user's ask

### `kronos`

Kronos: database and invoice credentials per environment, sign-in and sign-out.

- **Topic**: Kronos
- **On in**: `alteos`
- **Knowledge**: skill `kronos`; skill `kronos-login`; skill `kronos-logout`
- **Enforcement**: auto mode allow: `kronos.py creds` for a short-lived read-only database user
- **State**: `~/.kronos-tokens` and `~/.kronos-secrets`

### `local-stack`

The shared local stack bench/alteos-local-stack: up, down, build, watch, and Docker cleanup.

- **Topic**: the local stack
- **On in**: `alteos`
- **Instructions**: `rules/local-stack.md`
- **Knowledge**: skill `local-up`; skill `local-down`; skill `local-build`; skill `local-watch`; skill `docker-cleanup`
- **Enforcement**: allow `Bash(uv run .claude/skills/docker-cleanup/scripts/remove.py *)`; auto mode soft deny: `docker rmi` and `docker volume rm` of `alteos-local-stack_*`
- **State**: `.workspace/local-stack-board.md`, the claim board of the stack
- **In no group**: setting `skillOverrides` for `docker-cleanup`, `local-watch`

### `okf`

okf, the local docs in bench/okf, read beside docs/ and moved with okf-move.

- **Topic**: okf
- **On in**: `alteos`
- **Instructions**: `rules/okf.md`
- **Knowledge**: skill `okf-move`

### `prod-config`

Pulling a deployed product configuration.

- **Topic**: product configurations
- **On in**: `alteos`
- **Knowledge**: skill `prod-config-pull`

### `prok-integration`

prok in the Alteos workspace: every backend call through .workspace/prok, and the auto mode rule for prok runs; prok's own Install agent skill brings its skill.

- **Topic**: prok
- **On in**: `alteos`
- **Instructions**: `rules/prok-integration.md`
- **Enforcement**: auto mode allow: a read-only `prok run` against a deployed environment
- **State**: the prok workspace `.workspace/prok`

### `remote-env`

Deployed environments: reads by the agent, the E2E suite, and the confirm on a remote run.

- **Topic**: deployed environments
- **On in**: `alteos`
- **Instructions**: `rules/remote-env.md`
- **Knowledge**: skill `remote-env-test`; `docs/remote-env-debugging.md`
- **Enforcement**: hook on `PreToolUse`: `Bash hooks/remote-run-confirm.py`, a gate

### `secrets`

The secrets guard on every read, write and shell call.

- **Topic**: secrets
- **On in**: `alteos`
- **Instructions**: `rules/secrets.md`
- **Enforcement**: hook on `PreToolUse`: `Read|Edit|MultiEdit|Write|Grep|Glob|NotebookEdit|Bash hooks/secrets-guard.py`, a gate
