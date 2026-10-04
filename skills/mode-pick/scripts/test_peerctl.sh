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
rm -rf "$PEERCTL_STATE"
exit $fail
