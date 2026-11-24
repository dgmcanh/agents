#!/bin/sh
# Self-check for cap-targets.sh on a temp workspace: prints ok or FAIL per case.
here=$(cd "$(dirname "$0")" && pwd); r=$(mktemp -d); trap 'rm -rf "$r"' EXIT
fail=0
crate() {
  mkdir -p "$r/$1/src" "$r/$1/target/debug/deps" && : >"$r/$1/src/lib.rs"
  printf '[package]\nname = "x"\nversion = "0.1.0"\nedition = "2021"\n' >"$r/$1/Cargo.toml"
  dd if=/dev/zero of="$r/$1/target/debug/deps/libx.rlib" bs=1k count=64 2>/dev/null
}
tag() { echo 'Signature: 8a477f597d28d172789f06886806bc55' >"$r/$1/target/CACHEDIR.TAG"; }
idle() { find "$r/$1/target" -exec touch -t 202601010000 {} +; }
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
built() { [ -f "$r/$1/target/debug/deps/libx.rlib" ] && echo kept || echo cleaned; }

crate source/app; tag source/app; idle source/app
crate source/busy; tag source/busy
crate source/plain; idle source/plain
crate source/untagged; idle source/untagged; echo '{}' >"$r/source/untagged/target/.rustc_info.json"; idle source/untagged
crate source/cross; tag source/cross; idle source/cross
mkdir -p "$r/source/cross/target/aarch64-apple-darwin/debug/deps"
touch -t 202601010000 "$r/source/cross/target" "$r/source/cross/target/aarch64-apple-darwin" "$r/source/cross/target/aarch64-apple-darwin/debug"
crate source/app/node_modules/pkg; tag source/app/node_modules/pkg; idle source/app/node_modules/pkg
crate .workspace/.wt/app-x; tag .workspace/.wt/app-x; idle .workspace/.wt/app-x
crate source/orphan; tag source/orphan; idle source/orphan; rm "$r/source/orphan/Cargo.toml"

sh "$here/cap-targets.sh" "$r" 1
ok "$(built source/app)" kept "a target under the cap is left"
ok "$([ -e "$r/.workspace/cap-targets.log" ] && echo log || echo none)" none "a run that cleans nothing writes no log"

sh "$here/cap-targets.sh" "$r" 0
ok "$(built source/app)" cleaned "an idle checkout target over the cap is cleaned"
ok "$(built .workspace/.wt/app-x)" cleaned "an idle worktree target over the cap is cleaned"
ok "$(built source/busy)" kept "a target written in the last 30 minutes is left"
ok "$(built source/cross)" kept "a target a --target build wrote to in the last 30 minutes is left"
ok "$(built source/plain)" kept "a target folder with no CACHEDIR.TAG is left"
ok "$(built source/untagged)" cleaned "a cargo target that lost its CACHEDIR.TAG, known by .rustc_info.json, is cleaned"
ok "$(built source/app/node_modules/pkg)" kept "a target under node_modules is left"
ok "$(built source/orphan)" kept "a target cargo cannot clean is left"
ok "$(grep -c 'cleaned.*source/app/target$' "$r/.workspace/cap-targets.log")" 1 "the log names each cleaned target"
ok "$(grep -c 'cargo clean failed.*source/orphan/target$' "$r/.workspace/cap-targets.log")" 1 "the log names a target cargo could not clean"
ok "$(wc -l <"$r/.workspace/cap-targets.log" | tr -d ' ')" 4 "the log holds no line for a target it left alone"
exit $fail
