#!/bin/sh
# Self-check for stale-targets.sh on a temp workspace: prints ok or FAIL per case.
here=$(cd "$(dirname "$0")" && pwd); r=$(mktemp -d); trap 'rm -rf "$r"' EXIT
tag() { mkdir -p "$r/$1" && touch "$r/$1/CACHEDIR.TAG"; }
tag source/app/target; tag source/app/target/debug/build/x/target; tag source/app/node_modules/pkg/target
tag .workspace/.wt/app-x/target; mkdir -p "$r/source/lib/target" "$r/.workspace/board"
out=$(sh "$here/stale-targets.sh" "$r")
fail=0
check() { if printf '%s\n' "$out" | grep -q "$2"; then if [ "$1" = has ]; then echo "ok   $3"; else echo "FAIL $3"; fail=1; fi; else if [ "$1" = has ]; then echo "FAIL $3"; fail=1; else echo "ok   $3"; fi; fi; }
check has 'source/app/target	(checkout)' 'a checkout target is listed as (checkout)'
check has '.workspace/.wt/app-x/target	-' 'a worktree target is listed'
check not 'debug/build' 'a target inside a target is not listed'
check not 'node_modules' 'a target under node_modules is not listed'
check not 'source/lib/target' 'a target with no CACHEDIR.TAG is not listed'
exit $fail
