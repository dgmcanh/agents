#!/usr/bin/env bash
# Merge each open PR's own base into its head and push it back; the repos-sync skill, phase 2, says the rest.
# Args: zero or more PR URLs; zero = every open PR any logged-in gh account opened.
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

work="${TMPDIR:-/tmp}/pr-update"
mkdir -p "$work"
map="$work/repos.tsv"
queue="$work/queue.tsv"
: > "$queue"

# Fast-forward a local branch to $3, inside its worktree when one has it checked out; prints a note for the result line.
ff_local() {
  case $(ff_branch "$1" "$2" "$3") in
    ok)          printf ' + local %s' "$2" ;;
    ok-worktree) printf ' + local %s (in its worktree)' "$2" ;;
    dirty)       printf ' (local %s dirty in its worktree, left alone)' "$2" ;;
    diverged)    printf ' (local %s diverged, left alone)' "$2" ;;
  esac
}

# owner/repo -> local checkout, from the remotes of every repo under a bench/ or source/ folder
find ~/workspace/*/bench ~/workspace/*/source -maxdepth 2 -name .git -not -path '*/node_modules/*' 2>/dev/null | while read -r gitdir; do
  d=$(dirname "$gitdir")
  url=$(git -C "$d" remote get-url origin 2>/dev/null) || continue
  printf '%s\t%s\n' "$(echo "$url" | sed -E 's#.*github.com[:/]##; s#\.git$##')" "$d"
done > "$map"

if [ $# -gt 0 ]; then
  prs="$*"
else
  logins=$(gh auth status -h github.com --json hosts --jq '.hosts["github.com"][].login' 2>/dev/null)
  prs=$(for u in ${logins:-@active}; do
    as_owner "$u" gh search prs --author=@me --state=open --limit 50 --json url --jq ".[].url + \"|$u\""
  done)
  [ -z "$prs" ] && { echo "no open PRs"; exit 0; }
fi

# --- collect what is actually updatable ---
for pr in $prs; do
  # url|login from the search: the account that opened it reads and pushes it; a URL given by hand uses its owner
  acct=${pr#*|}; pr=${pr%%|*}
  [ "$acct" = "$pr" ] && acct=$(echo "$pr" | sed -E 's#.*github.com/([^/]+)/.*#\1#')
  meta=$(as_owner "$acct" gh pr view "$pr" --json number,state,headRefName,baseRefName,headRepositoryOwner,headRepository,isCrossRepository 2>/dev/null) || { echo "SKIP $pr: cannot read PR"; continue; }
  num=$(echo "$meta"    | jq -r .number)
  state=$(echo "$meta"  | jq -r .state)
  head=$(echo "$meta"   | jq -r .headRefName)
  base=$(echo "$meta"   | jq -r .baseRefName)
  howner=$(echo "$meta" | jq -r .headRepositoryOwner.login)
  hrepo=$(echo "$meta"  | jq -r .headRepository.name)
  cross=$(echo "$meta"  | jq -r .isCrossRepository)
  slug=$(echo "$pr" | sed -E 's#.*github.com/([^/]+/[^/]+)/pull/.*#\1#')

  [ "$state" = OPEN ] || { echo "SKIP $pr: state $state"; continue; }
  repo=$(awk -F'\t' -v s="$slug" '$1==s{print $2; exit}' "$map")
  [ -z "$repo" ] && { echo "SKIP $pr: no local checkout under bench/ or source/"; continue; }
  # a PR only counts when its feature branch exists locally
  git -C "$repo" show-ref -q --verify "refs/heads/$head" || { echo "SKIP $pr: no local branch $head"; continue; }

  head_url="https://github.com/$slug.git"
  [ "$cross" = true ] && head_url="https://github.com/$howner/$hrepo.git"
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$pr" "$num" "$head" "$base" "$slug" "$head_url" "$repo" "$acct" >> "$queue"
done
[ -s "$queue" ] || { echo "nothing to update"; exit 0; }

# --- bottom-up order: a PR waits for the PR its base branch belongs to ---
order="$work/order.tsv"; : > "$order"
while [ -s "$queue" ]; do
  pick=$(awk -F'\t' 'NR==FNR{h[$5"\t"$3]=1; next} !($5"\t"$4 in h){print FNR; exit}' "$queue" "$queue")
  if [ -z "$pick" ]; then cat "$queue" >> "$order"; : > "$queue"; break; fi   # cycle: keep the given order
  sed -n "${pick}p" "$queue" >> "$order"
  sed -i '' "${pick}d" "$queue" 2>/dev/null || sed -i "${pick}d" "$queue"
done

# --- update, in that order ---
while IFS=$'\t' read -r pr num head base slug head_url repo acct; do
  wt="$work/$(echo "$slug" | tr / -)-$num"
  as_owner "$acct" git -C "$repo" fetch -q "$head_url" "$head" || { echo "FAIL $pr: fetch head"; continue; }
  head_sha=$(git -C "$repo" rev-parse FETCH_HEAD)

  if [ -d "$wt" ]; then
    [ "$(resolved_wt "$wt" "$head_sha")" = resolved ] || { echo "SKIP $pr: worktree $wt still there (unresolved conflict?)"; continue; }
    echo "OK   $pr: conflict resolved and pushed$(ff_local "$repo" "$head" "$head_sha")"
    git -C "$repo" worktree remove "$wt"
    continue
  fi

  # push local commits the remote head lacks first, fast-forward only, so the PR carries them before the merge
  push_note=""
  case $(as_owner "$acct" push_local "$repo" "$head" "$head_url" "$head_sha") in
    pushed)   head_sha=$(git -C "$repo" rev-parse "refs/heads/$head"); push_note=" + pushed local $head" ;;
    diverged) push_note=" (local $head diverged, not pushed)" ;;
    fail)     echo "FAIL $pr: pushing local $head rejected (remote moved?)"; continue ;;
  esac
  as_owner "$acct" git -C "$repo" fetch -q origin "$base" || { echo "FAIL $pr: fetch base"; continue; }
  base_sha=$(git -C "$repo" rev-parse FETCH_HEAD)
  base_note=$(ff_local "$repo" "$base" "$base_sha")

  if git -C "$repo" merge-base --is-ancestor "$base_sha" "$head_sha"; then
    echo "OK   $pr: already has $base$push_note$(ff_local "$repo" "$head" "$head_sha")$base_note"
    continue
  fi

  # detached worktree: the shared checkout's branches are never touched
  git -C "$repo" worktree add -q --detach "$wt" "$head_sha" || { echo "FAIL $pr: worktree"; continue; }

  if git -C "$wt" merge --no-edit "$base_sha" >/dev/null 2>&1; then
    if as_owner "$acct" git -C "$wt" push -q "$head_url" "HEAD:refs/heads/$head"; then
      merged=$(git -C "$wt" rev-parse HEAD)
      echo "OK   $pr: merged $base into $head, pushed$push_note$(ff_local "$repo" "$head" "$merged")$base_note"
      git -C "$repo" worktree remove --force "$wt"
    else
      echo "FAIL $pr: push rejected (head moved?) — worktree $wt"
    fi
  else
    echo "CONFLICT $pr:$push_note merging $base into $head — resolve in $wt, then: git -C $wt commit --no-edit && git -C $wt push $head_url HEAD:refs/heads/$head"
    git -C "$wt" diff --name-only --diff-filter=U | sed 's/^/    /'
  fi
done < "$order"
