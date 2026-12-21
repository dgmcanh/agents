#!/bin/sh
# List your open PRs whose head is behind their base.
set -eu
case "${1:-}" in -h|--help) echo "usgae: sync.sh [REPO...]"; exit 0 ;; esac
for repo in "${@:-alteos-gmbh/monorepo}"; do
  tally pr list --repo "$repo" --author @me --state open --json number,headRefName,baseRefName |
    jq -r '.[] | "\(.number) \(.headRefName) \(.baseRefName)"' |
    while read -r n head base; do
      behind=$(tally api "repos/$repo/compare/$head...$base" --jq .ahead_by)
      [ "$behind" -gt 0 ] && echo "$repo#$n $head is $behind behind $base"
    done
done
