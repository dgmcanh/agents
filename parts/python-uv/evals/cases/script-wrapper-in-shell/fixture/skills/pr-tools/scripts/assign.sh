#!/bin/sh
# Assign a PR to yourself.
set -eu
[ $# -eq 2 ] || { echo "usage: assign.sh REPO NUMBER" >&2; exit 2; }
tally pr edit "$2" --repo "$1" --add-assignee @me
