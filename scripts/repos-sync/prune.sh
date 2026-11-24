#!/usr/bin/env bash
# Remove spent worktrees and local branches. No flag = report; --branches deletes branches; --yes deletes both.
# Safety rules live in the repos-sync skill, phase 3: merged PR holds the tip, no open PR, worktree clean.
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"
wt_yes=0; br_yes=0
case "${1:-}" in
  --yes) wt_yes=1; br_yes=1 ;;
  --branches) br_yes=1 ;;
esac

# true when the commit is the head of any merged PR, whatever its branch was called
merged_head() { awk -v t="$1" '$2==t{f=1} END{exit !f}' <<< "$merged"; }

# true when the branch tip is a merged PR's head, or for one of its own merged PRs an ancestor of
# the head or held whole by the merge commit (checking every merged PR would cost one call per PR)
landed() {
  local tip oid mc
  tip=$(git -C "$1" rev-parse -q --verify "refs/heads/$2") || return 1
  merged_head "$tip" && return 0
  for oid in $(awk -v b="$2" '$1==b{print $2 "/" $3}' <<< "$merged"); do
    mc=${oid#*/}; oid=${oid%/*}
    [ "$tip" = "$oid" ] && return 0
    git -C "$1" cat-file -e "$oid^{commit}" 2>/dev/null &&
      git -C "$1" merge-base --is-ancestor "$tip" "$oid" && return 0
    contained "$1" "$tip" "$mc" && return 0
  done
  return 1
}

prune_repo() {
  local repo=$1 slug prs merged closed open main wts dets busy gone kept path branch head br c note

  # stale admin records for directories that are already gone
  git -C "$repo" worktree prune
  ignore_noise "$repo"

  slug=$(git -C "$repo" remote get-url origin 2>/dev/null | sed -E 's#.*github.com[:/]##; s#\.git$##')
  [ -z "$slug" ] && return
  # one call: --state closed holds the merged PRs too, told apart by mergedAt
  prs=$(as_owner "${slug%%/*}" gh pr list --repo "$slug" --state closed --limit 1000 --json headRefName,headRefOid,number,mergedAt,mergeCommit \
    --jq '.[] | "\(.headRefName) \(.headRefOid) \(.number) \(.mergedAt != null) \(.mergeCommit.oid // "-")"' 2>/dev/null) ||
    { echo "$repo: gh pr list failed, skipped"; return; }
  merged=$(awk '$4=="true"{print $1, $2, $5}' <<< "$prs")
  closed=$(awk '$4=="false"{print $1, $2, $3}' <<< "$prs")
  open=" $(as_owner "${slug%%/*}" gh pr list --repo "$slug" --state open --limit 1000 \
    --json headRefName --jq '.[].headRefName' 2>/dev/null | tr '\n' ' ')"

  main=$(cd "$repo" && pwd)
  wts=$(git -C "$repo" worktree list --porcelain | awk '
    /^worktree /{p=substr($0,10)} /^branch /{print p"\t"substr($0,19)}')

  while IFS=$'\t' read -r path branch; do
    { [ -z "$path" ] || [ "$path" = "$main" ]; } && continue
    case "$open" in *" $branch "*) echo "keep   $path ($branch: open PR)"; continue ;; esac
    if ! landed "$repo" "$branch"; then
      c=$(closed_pr "$repo" "$branch" "$closed")
      echo "keep   $path ($branch: ${c:-no merged PR holding its tip})"; continue
    fi
    [ -n "$(git -C "$path" status --porcelain)" ] && { echo "keep   $path ($branch: dirty)"; continue; }

    if [ "$wt_yes" = 0 ]; then
      echo "would remove $path ($branch: PR merged, clean)"
      continue
    fi
    if git -C "$repo" worktree remove "$path"; then
      # -D, because landed() already proved every commit is in a merged PR
      note=$(git -C "$repo" branch -D "$branch" >/dev/null 2>&1 && echo " + branch" || echo " (branch kept)")
      echo "removed $path ($branch)$note"
    else
      echo "FAIL   $path ($branch): worktree remove"
    fi
  done <<< "$wts"

  # detached worktrees: nothing is lost when clean and HEAD is on a remote branch or a merged PR's head
  dets=$(git -C "$repo" worktree list --porcelain | awk '/^worktree /{p=substr($0,10)} /^detached/{print p}')
  while IFS= read -r path; do
    { [ -z "$path" ] || [ "$path" = "$main" ]; } && continue
    head=$(git -C "$path" rev-parse HEAD 2>/dev/null) || { echo "keep   $path (detached: unreadable)"; continue; }
    if [ -z "$(git -C "$repo" for-each-ref --contains "$head" --count 1 refs/remotes)" ] && ! merged_head "$head"; then
      echo "keep   $path (detached: HEAD on no remote branch)"; continue
    fi
    [ -n "$(git -C "$path" status --porcelain)" ] && { echo "keep   $path (detached: dirty)"; continue; }
    if [ "$wt_yes" = 0 ]; then
      echo "would remove $path (detached, clean, HEAD on remote)"
    elif git -C "$repo" worktree remove "$path"; then
      echo "removed $path (detached)"
    else
      echo "FAIL   $path (detached): worktree remove"
    fi
  done <<< "$dets"

  # branches no worktree has checked out, the main checkout included
  busy=" $(git -C "$repo" worktree list --porcelain | awk '/^branch /{printf "%s ", substr($0,19)}')"
  gone=""; kept=""
  for br in $(git -C "$repo" for-each-ref --format='%(refname:short)' refs/heads/); do
    case "$busy$open" in *" $br "*) continue ;; esac
    if landed "$repo" "$br"; then
      if [ "$br_yes" = 1 ]; then
        git -C "$repo" branch -D -q "$br" && gone="$gone $br" || kept="$kept $br(failed)"
      else
        gone="$gone $br"
      fi
    elif awk -v b="$br" '$1==b{f=1} END{exit !f}' <<< "$merged"; then
      kept="$kept $br(commits-after-merge)"
    else
      c=$(closed_pr "$repo" "$br" "$closed")
      [ -n "$c" ] && kept="$kept $br($c)"
    fi
  done
  if [ -n "$gone$kept" ]; then
    echo "$repo branches $([ "$br_yes" = 1 ] && echo deleted || echo would-delete):${gone:- none}${kept:+ kept:$kept}"
  fi
}

shopt -s nullglob
repos=(); for r in source/*/ bench/*/; do [ -d "$r/.git" ] && repos+=("${r%/}"); done
in_parallel prune_repo "${repos[@]}"
