#!/bin/sh
# Feeds Bash calls to the cargo target guard and checks what it refuses and lets through; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/../.." && pwd)
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
X=$(mktemp -d)
trap 'rm -rf "$X"' EXIT
mkdir -p "$X/main/.git" "$X/main/target" "$X/wt" "$X/scratch"
echo "gitdir: $X/main/.git/worktrees/wt" > "$X/wt/.git"
call() { python3.14 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":"Bash","cwd":sys.argv[2],"tool_input":{"command":sys.argv[1]}}))' "$1" "$2"; }
code() { call "$1" "${2:-$X/wt}" | python3.14 "$H/hooks/cargo-target.py" >/dev/null 2>&1; echo $?; }
err() { call "$1" "${2:-$X/wt}" | python3.14 "$H/hooks/cargo-target.py" 2>&1 >/dev/null; }
ok "$(code "cd $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test -p a")" 2 "a worktree build on the main checkout's target/ is refused"
ok "$(code "CARGO_TARGET_DIR=$X/main/target cargo build -p a")" 2 "the session's own folder counts when no cd comes first"
ok "$(code "cd $X/wt && CARGO_TARGET_DIR=$X/main/target claude -p 'go'")" 2 "a session started with it is refused too"
ok "$(code "export CARGO_TARGET_DIR=$X/main/target; cargo test")" 2 "an export is refused"
ok "$(code "cd $X/wt && env CARGO_TARGET_DIR=\"$X/main/target\" cargo test")" 2 "a quoted value under env is refused"
ok "$(err "cd $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test" | grep -c "cp -c -R $(cd "$X" && pwd -P)/main/target $(cd "$X" && pwd -P)/wt/target")" 1 "the refusal names the seed command"
ok "$(err "cd $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test" | grep -ci 'nothing in this call ran')" 1 "the refusal says the chained steps did not run"
ok "$(code "cd $X/wt && CARGO_TARGET_DIR=$X/wt/target cargo test")" 0 "the checkout's own target/ passes"
ok "$(code "cd $X/main && CARGO_TARGET_DIR=target cargo test" "$X")" 0 "a relative target/ of the checkout passes"
ok "$(code "cd $X/wt && CARGO_TARGET_DIR=$X/scratch/target cargo test")" 0 "a target/ outside every checkout passes"
ok "$(code "cd $X/wt && CARGO_TARGET_DIR=\$M/target cargo test")" 0 "a value the shell expands is not judged"
ok "$(code "echo \"CARGO_TARGET_DIR=$X/main/target\"")" 0 "a mention inside a string passes"
ok "$(code "cargo test -p a")" 0 "a build with no CARGO_TARGET_DIR passes"
ok "$(code "cd $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test" "$X/scratch")" 2 "the cd wins over the session's folder"
ok "$(code "set -e
cd $X/wt
CARGO_TARGET_DIR=$X/main/target cargo test" "$X/main")" 2 "a cd on an earlier line counts"
ok "$(code "set -e
cd $X/wt
CARGO_TARGET_DIR=$X/wt/target cargo test" "$X/main")" 0 "a cd on an earlier line makes the own target/ pass"
ok "$(code "  cd $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test" "$X/main")" 2 "a cd after leading spaces counts"
ok "$(code "if true; then cd $X/wt; fi; CARGO_TARGET_DIR=$X/main/target cargo test" "$X/main")" 2 "a cd after then counts"
ok "$(code "(cd $X/main && ls); CARGO_TARGET_DIR=$X/wt/target cargo test")" 0 "a cd inside a subshell ends with it"
ok "$(code "(cd $X/main && ls); CARGO_TARGET_DIR=$X/main/target cargo test")" 2 "after a subshell the outer folder counts"
ok "$(code "W=$X/wt; cd \"\$W\" && CARGO_TARGET_DIR=$X/wt/target cargo test" "$X/main")" 0 "after a cd the shell expands, nothing is judged"
ok "$(code "git commit -m \"don't\" && CARGO_TARGET_DIR=$X/main/target cargo test")" 2 "an apostrophe inside double quotes does not hide it"
ok "$(code "cat > note.md <<'E'
CARGO_TARGET_DIR=$X/main/target cargo test
E")" 0 "a mention in a heredoc body passes"
ok "$(code "# CARGO_TARGET_DIR=$X/main/target
cargo test")" 0 "a mention in a comment passes"
ok "$(code "echo CARGO_TARGET_DIR=$X/main/target")" 0 "an argument of another command passes"
ok "$(code "export CARGO_TARGET_DIR=$X/main/target; cd $X/wt && cargo test" "$X/main")" 2 "an export is judged at each later cd"
R=$(cd "$X" && pwd -P)
ok "$(code "CARGO_TARGET_DIR=$X/wt/target cargo test" "$R/wt")" 0 "the own target/ spelt through a symlink passes"
ln -s "$X/main/target" "$X/scratch/t"
ok "$(code "CARGO_TARGET_DIR=$X/scratch/t cargo test")" 2 "a link to another checkout's target/ is refused"
ok "$(code "cd $X/wt && env CARGO_INCREMENTAL=0 CARGO_TARGET_DIR=$X/main/target cargo test")" 2 "a second assignment after env is judged"
ok "$(code "export CARGO_INCREMENTAL=0 CARGO_TARGET_DIR=$X/main/target && cargo test")" 2 "a second assignment after export is judged"
ok "$(code "env -u RUSTFLAGS CARGO_TARGET_DIR=$X/main/target cargo test")" 2 "an assignment after env's options is judged"
ok "$(code "echo env CARGO_TARGET_DIR=$X/main/target")" 0 "an env that is an argument of another command passes"
ok "$(code "pushd $X/main; ls; popd; CARGO_TARGET_DIR=$X/main/target cargo test")" 2 "popd returns to the folder before pushd"
ok "$(code "pushd $X/main; ls; popd; CARGO_TARGET_DIR=$X/wt/target cargo test")" 0 "after popd the own target/ passes"
ok "$(code "cd -P $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test" "$X/main")" 2 "an option to cd is no folder"
ok "$(code "cd -- $X/wt && CARGO_TARGET_DIR=$X/main/target cargo test" "$X/main")" 2 "cd -- is followed by the folder"
ok "$(code "cd - && CARGO_TARGET_DIR=$X/main/target cargo test")" 0 "after cd - the folder is unknown and nothing is judged"
exit $fail
