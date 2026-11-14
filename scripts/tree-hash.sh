#!/bin/sh
# tree-hash.sh [dir]: git's tree id of the working tree, tracked and untracked files with their modes, through a temporary
# index so the real one is untouched, then each submodule's own id; ignored files are not in it.
cd "${1:-.}" && cd "$(git rev-parse --show-toplevel)" || exit 1
T=$(mktemp) && trap 'rm -f "$T"' EXIT
GIT_INDEX_FILE=$T git read-tree HEAD && GIT_INDEX_FILE=$T git add -A && GIT_INDEX_FILE=$T git write-tree || exit 1
git submodule foreach --quiet --recursive 'echo "$displaypath $(GIT_INDEX_FILE=$(mktemp) sh -c "git read-tree HEAD && git add -A && git write-tree; rm -f \$GIT_INDEX_FILE")"'
