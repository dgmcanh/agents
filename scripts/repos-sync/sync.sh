#!/usr/bin/env bash
# Fetch every repo under the current workspace's source/ folder and fast-forward its local branches.
# Run from the workspace root (the folder that holds source/).
# Never checks out, never merges anything that is not a fast-forward.
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

shopt -s nullglob
repos=(source/*/)
[ ${#repos[@]} -gt 0 ] || { echo "no source/ folder here — run this from the workspace root"; exit 1; }

sync_repo() {
  local repo=$1 name=${1%/} out cur dirty ff skip br up tgt
  local owner; owner=$(git -C "$repo" remote get-url origin 2>/dev/null | sed -E 's#.*github.com[:/]([^/]+)/.*#\1#')
  if ! out=$(as_owner "$owner" git -C "$repo" fetch --all --prune --tags 2>&1); then
    echo "$name: FETCH FAILED: $out"
    return
  fi
  ignore_noise "$repo"
  cur=$(git -C "$repo" branch --show-current)
  dirty=$(git -C "$repo" status --porcelain | head -1)
  ff=""; skip=""
  for br in $(git -C "$repo" for-each-ref --format='%(refname:short)' refs/heads/); do
    up=$(git -C "$repo" rev-parse --abbrev-ref --symbolic-full-name "$br@{u}" 2>/dev/null) || continue
    tgt=$(git -C "$repo" rev-parse -q --verify "$up") || continue
    case $(ff_branch "$repo" "$br" "$tgt") in
      ok|ok-worktree) ff="$ff $br" ;;
      uptodate|ahead) ;;
      dirty)          skip="$skip $br(dirty)" ;;
      diverged)       skip="$skip $br(diverged)" ;;
      *)              skip="$skip $br(failed)" ;;
    esac
  done
  echo "$name [${cur:-detached}]${dirty:+ dirty} ff:${ff:- none} skipped:${skip:- none}"
}

git_repos=(); for r in "${repos[@]}"; do [ -d "$r/.git" ] && git_repos+=("$r"); done
in_parallel sync_repo "${git_repos[@]}"
