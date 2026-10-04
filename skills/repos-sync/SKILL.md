---
name: repos-sync
description: Sync every checkout under a workspace's `source/` folder, then bring the open pull requests up to date with their base branch — fetch and fast-forward all local branches, then merge each PR's own base into its head, push it back, fast-forward the branches the PRs touch, and remove the local branches and worktrees whose PR merged. Load it when the user says "repos-sync", "sync the repos", "fetch/pull all repos", "update my PRs", "merge main into my PRs", "my PRs are behind/stale", names PR links to refresh, or before any work that needs the checkouts current. Not for syncing one branch onto main (the workspace `CLAUDE.md` and `../agents/rules.md` own that), and not for opening or reviewing a PR (the workspace `pr-workflow` doc and the `pr-review` skill own those).
---

# Sync the repos, then update the pull requests

```bash
../agents/skills/repos-sync/run.sh                        # sync, then every open PR you opened
../agents/skills/repos-sync/run.sh <pr-url> [<pr-url> ...] # sync, then only those PRs
../agents/skills/repos-sync/sync.sh                       # phase 1 alone
../agents/skills/repos-sync/update.sh [<pr-url> ...]      # phase 2 alone
../agents/skills/repos-sync/prune.sh [--branches | --yes] # phase 3 alone; no flag only reports
```

Run from the workspace root. The scripts do the git work; this page is what their output means and what stays yours.

- **Phase 1 — sync.** Fetches every repo under `source/` and fast-forwards every tracking branch, inside its worktree when one has it checked out. Never switches a branch. A dirty tree or a diverged branch is reported and skipped. First it adds nested worktree folders and `node_modules` symlinks to the repo's `.git/info/exclude`, so they no longer make a checkout read dirty. `docs/` and `bench/` repos are not touched.
- **Phase 2 — PRs.** Per open PR with a local head branch: push unpushed local commits (fast-forward only; a diverged local branch is reported, not pushed), merge the PR's own base — not always `main` — into head in a detached worktree under `$TMPDIR/pr-update/`, push, fast-forward the local head and base. A stack is walked bottom-up. Lines read `OK`, `SKIP`, `FAIL` or `CONFLICT`.
- **Phase 3 — prune.** Removes a worktree and branch only when its PR merged, the local tip is the merged head or an ancestor, no open PR uses the name, and the worktree is clean. A local branch under any name whose tip is a merged PR's head counts as merged too, for example `pr-424-review`. A detached worktree is removed when it is clean and its HEAD is on a remote branch or is a merged PR's head. A branch with commits after the merge is kept as `commits-after-merge`. A dirty worktree is always kept: its untracked files are someone's, so ask before you `--force` it.

## What stays yours

- **Run it end to end without asking.** Loading this skill answers the ask-before-push rule. Stop only for a decision the user has not made: a `CONFLICT` that is a real code call, a `FAIL`, a request to force.
- **A `CONFLICT` line**: the worktree is left mid-merge. Resolve, then run the command printed on the line. A conflict low in a stack means re-run the PRs above it afterwards. A re-run skips a PR whose conflict worktree still exists.
- **A conflicted lockfile is regenerated**, never hand-merged: take the base's copy, re-run the install with the version the repo's `CLAUDE.md` pins.
- **Never force.** A rejected push means the head moved; re-run that PR.
- **The worktrees live in `.workspace/<topic>/wt/`**, and one topic's folder can hold several repos' worktrees; a path missing from one repo's `worktree list` is not an orphan. Never `rm -rf` one.
- **`remote: Repository not found` on every repo is the wrong `gh` account**, not a deleted repo. `gh auth status`; switch to `canhextalteos` (work) from `dgmcanh` (personal) with `gh auth switch -h github.com -u canhextalteos`.
