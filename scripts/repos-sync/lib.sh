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

# resolved_wt <wt> <remote-head-sha>: a CONFLICT worktree whose merge is committed, clean and pushed is done.
# Echoes one word: resolved | pending
resolved_wt() {
  local wt=$1 remote=$2
  git -C "$wt" rev-parse -q --verify MERGE_HEAD >/dev/null && { echo pending; return; }
  [ -n "$(git -C "$wt" status --porcelain)" ] && { echo pending; return; }
  [ "$(git -C "$wt" rev-parse HEAD)" = "$remote" ] && echo resolved || echo pending
}

# closed_pr <repo> <branch> <closed-list>: echo "closed-unmerged #<n>", plus ", local commits after it" when that PR misses the tip.
# Echoes nothing when the branch has no closed-unmerged PR. <closed-list> lines: "<headRefName> <headRefOid> <number>".
closed_pr() {
  local tip oid n last=""
  tip=$(git -C "$1" rev-parse -q --verify "refs/heads/$2") || return 0
  while read -r _ oid n; do
    last=$n
    if [ "$tip" = "$oid" ] || { git -C "$1" cat-file -e "$oid^{commit}" 2>/dev/null &&
        git -C "$1" merge-base --is-ancestor "$tip" "$oid"; }; then
      echo "closed-unmerged #$n"; return 0
    fi
  done < <(awk -v b="$2" '$1==b' <<< "$3")
  [ -n "$last" ] && echo "closed-unmerged #$last, local commits after it"
  return 0
}

# in_parallel <fn> <repo>...: run <fn> <repo> for every repo at once, then print each one's output in the given order.
in_parallel() {
  local fn=$1 out i=0 r; shift
  out=$(mktemp -d)
  for r in "$@"; do i=$((i + 1)); "$fn" "$r" > "$out/$i" 2>&1 & done
  wait
  for ((r = 1; r <= i; r++)); do cat "$out/$r"; done
  rm -rf "$out"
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
