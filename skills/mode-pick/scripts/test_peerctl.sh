#!/bin/sh
# Checks peerctl's start guards without starting a peer; prints FAIL lines and exits 1 on any.
P=${P:-$(dirname "$0")/peerctl.py}
export PEERCTL_STATE=$(mktemp -d)
fail=0
refused() { # refused <label> <args...>
  label=$1; shift
  out=$(python3 "$P" "$@" 2>&1); code=$?
  if [ "$code" != 0 ] && [ -z "$(ls "$PEERCTL_STATE")" ]; then echo "ok   $label refused"; else echo "FAIL $label: exit $code, state $(ls "$PEERCTL_STATE")"; fail=1; fi
}
refused "start --help" start --help
refused "start with no name" start
refused "an unknown option" start pc-test --bogus 1
refused "an option with no value" start pc-test --model
T=$(mktemp)
printf '%s\n' '{"type":"assistant","message":{"usage":{"input_tokens":100,"cache_read_input_tokens":300,"cache_creation_input_tokens":0}}}' > "$T"
out=$(python3 "$P" context "$T" 1000 2>&1)
case "$out" in *"400 of 1000 tokens"*) echo "ok   context reads a transcript file";; *) echo "FAIL context on a transcript file: $out"; fail=1;; esac
rm -f "$T"
sh -c 'exit 0' & dead=$!; wait $dead
mkdir -p "$PEERCTL_STATE/pc-gone" && echo "driver $dead claude $dead" > "$PEERCTL_STATE/pc-gone/pid"
out=$(python3 "$P" stop pc-gone 2>&1)
if [ -e "$PEERCTL_STATE/pc-gone" ]; then echo "FAIL stop left the state folder: $out"; fail=1; else echo "ok   stop removes the state folder"; fi
rm -rf "$PEERCTL_STATE"
exit $fail
