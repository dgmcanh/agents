#!/usr/bin/env bash
# Shared by sync.sh and update.sh.

# ff_branch <repo> <branch> <target-sha>
# Fast-forward a local branch to <target-sha> without switching anything.
# Nothing has it checked out -> move the ref. Some worktree does -> ff-only
# merge inside that worktree, which is the only safe way to move it.
# Echoes one word: ok | ok-worktree | uptodate | dirty | diverged | fail
ff_branch() {
  local repo=$1 branch=$2 target=$3 cur wt
  cur=$(git -C "$repo" rev-parse -q --verify "refs/heads/$branch") || { echo fail; return; }
  [ "$cur" = "$target" ] && { echo uptodate; return; }
  git -C "$repo" merge-base --is-ancestor "$cur" "$target" || { echo diverged; return; }

  wt=$(git -C "$repo" worktree list --porcelain | awk -v b="branch refs/heads/$branch" '
    /^worktree /{p=substr($0,10)} $0==b{print p; exit}')

  if [ -z "$wt" ]; then
    git -C "$repo" update-ref "refs/heads/$branch" "$target" "$cur" && echo ok || echo fail
  elif [ -n "$(git -C "$wt" status --porcelain)" ]; then
    echo dirty
  else
    git -C "$wt" merge --ff-only -q "$target" && echo ok-worktree || echo fail
  fi
}

# push_local <repo> <branch> <remote-url> <remote-sha>
# Push a local branch that is ahead of what the remote holds, so the PR carries the
# work before anything is merged into it. Never a force: a branch that is not a strict
# fast-forward of <remote-sha> is left alone.
# Echoes one word: pushed | uptodate | diverged | fail
push_local() {
  local repo=$1 branch=$2 url=$3 remote=$4 cur
  cur=$(git -C "$repo" rev-parse -q --verify "refs/heads/$branch") || { echo fail; return; }
  [ "$cur" = "$remote" ] && { echo uptodate; return; }
  git -C "$repo" merge-base --is-ancestor "$remote" "$cur" || { echo diverged; return; }
  git -C "$repo" push -q "$url" "$cur:refs/heads/$branch" && echo pushed || echo fail
}

# ignore_noise <repo>: exclude nested worktree folders and node_modules symlinks (`node_modules/` misses a symlink),
# which otherwise make the checkout read dirty, so every branch in it is skipped.
ignore_noise() {
  local repo=$1 main ex wt top
  main=$(cd "$repo" && pwd -P)
  ex=$(git -C "$repo" rev-parse --path-format=absolute --git-common-dir)/info/exclude
  mkdir -p "$(dirname "$ex")"
  grep -qx 'node_modules' "$ex" 2>/dev/null || echo 'node_modules' >> "$ex"
  git -C "$repo" worktree list --porcelain | awk '/^worktree /{print substr($0,10)}' |
    while IFS= read -r wt; do
      case "$wt" in "$main"/*) ;; *) continue ;; esac
      top=${wt#"$main"/}; top=${top%%/*}
      git -C "$repo" check-ignore -q "$top/" || echo "/$top/" >> "$ex"
    done
}
