---
name: repos-sync
description: Sync every checkout under a workspace's `source/` folder, then bring the open pull requests up to date with their base branch — fetch and fast-forward all local branches, then merge each PR's own base into its head, push it back, fast-forward the branches the PRs touch, and remove the local branches and worktrees whose PR merged. Load it when the user says "repos-sync", "sync the repos", "fetch/pull all repos", "update my PRs", "merge main into my PRs", "my PRs are behind/stale", names PR links to refresh, or before any work that needs the checkouts current. Not for syncing one branch onto main (the workspace `CLAUDE.md` and `../agents/rules.md` own that), and not for opening or reviewing a PR (the workspace `pr-workflow` doc and the `pr-review` skill own those).
argument-hint: "[pr-url ...]"
---

# Sync the repos, then update the pull requests

```bash
S="$HOME"/workspace/agents/scripts/repos-sync
uv run "$S"/repos_sync.py                                # sync, then every open PR you opened
uv run "$S"/repos_sync.py run <pr-url> [<pr-url> ...]    # sync, then only those PRs
uv run "$S"/repos_sync.py sync                           # phase 1 alone
uv run "$S"/repos_sync.py update [<pr-url> ...]          # phase 2 alone
uv run "$S"/repos_sync.py prune [--branches | --yes]     # phase 3 alone; no flag only reports
```

Run from the workspace root. The scripts do the git work, with `scripts/repos-sync/gitops.py` holding the git checks they share with the `pr-land` skill's `clean-merged.py`; this page is what their output means and what stays yours.

Self-check after changing a script: `uv run "$S"/test_repos_sync.py`. Each case builds a throwaway repo; the update cases push only to a local bare repo.

- **Phase 1 — sync.** Fetches every repo under `source/` and fast-forwards every tracking branch, inside its worktree when one has it checked out. Never switches a branch. A dirty tree or a diverged branch is reported and skipped; nested worktrees and `node_modules` symlinks never count as dirty. `docs/` and `bench/` repos are not touched.
- **Phase 2 — PRs.** Per open PR with a local head branch: push unpushed local commits (fast-forward only; a diverged local branch is reported, not pushed), merge the PR's own base — not always `main` — into head in a detached worktree under `$TMPDIR/pr-update/`, push, fast-forward the local head and base. A stack is walked bottom-up. Lines read `OK`, `SKIP`, `FAIL` or `CONFLICT`.
- **Phase 3 — prune.** Removes a worktree and branch only when its PR merged, the local tip is the merged head, an ancestor of it, or held whole by its merge commit, no open PR uses the name, and the worktree is clean. A local branch under any name whose tip is a merged PR's head counts as merged too, for example `pr-424-review`. The last case covers a stack merged through GitHub, which rebases each head before the squash: `git merge-tree` of the tip into the merge commit leaves its tree unchanged. A detached worktree is removed when it is clean and its HEAD is on a remote branch or is a merged PR's head. A branch with commits after the merge is kept as `commits-after-merge`. A branch whose PR closed unmerged is kept as `closed-unmerged #<n>`, with `, local commits after it` when that PR's head misses the local tip. A dirty worktree is always kept: its untracked files are someone's, so ask before you `--force` it.
- **Phase 4 — board.** When the workspace has `.workspace/board/`, `board.py prs` lands each `in review` item with no reason whose pull requests have all merged on the merge commit of the one merged last: to `done` when it has proof, a file under `evidence/` or an `evidence:` path that exists, else to `in review --reason testing`. Then `board.py compact` compresses the large files of work done 2 months ago. The `board` skill owns what its lines mean.

## What stays yours

- **Run it end to end without asking.** The pushes are covered by the workspace `CLAUDE.md` exception "updating a pull request we opened needs no ask". Stop only for a decision the user has not made: a `CONFLICT` that is a real code call, a `FAIL`, a request to force.
- **A `CONFLICT` line**: the worktree is left mid-merge. Resolve, then run the command printed on the line. A conflict low in a stack means re-run the PRs above it afterwards. A re-run then finishes the PR: it fast-forwards the local head and removes the worktree. It skips a PR whose worktree is still mid-merge, dirty or not pushed.
- **A `closed-unmerged #<n>` line**: ask the user once whether the work is abandoned. On a yes, remove the worktree and `git branch -D` the branch, then check `gh pr list --base <branch> --state open` is empty and `git push origin --delete <branch>`. One yes covers the whole cleanup. Auto mode can block either delete, so after the checks hand the user one command for the whole cleanup to run with `!`. Never delete a `, local commits after it` branch without saying those commits are on no remote.
- **A `closed unmerged, needs a ruling` board line**: ask the user once whether the item is `done --reason "wont do"` or needs a new pull request, then move it with `board.py mv`.
- **A conflicted lockfile is regenerated**, never hand-merged: take the base's copy, re-run the install with the version the repo's `CLAUDE.md` pins.
- **Never force.** A rejected push means the head moved; re-run that PR.
- **The worktrees live in `.workspace/.wt/<name>`**, flat, several repos' trees side by side; a path missing from one repo's `worktree list` is not an orphan. Never `rm -rf` one.
- **`remote: Repository not found` on every repo is the wrong `gh` account**, not a deleted repo. Run `gh auth status`, then switch to the work account named in the workspace's user profile: `gh auth switch -h github.com -u <work login>`.
