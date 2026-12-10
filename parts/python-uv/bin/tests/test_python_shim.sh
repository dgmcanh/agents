#!/bin/sh
# Runs the python3 shim first on PATH in a throwaway tree; checks where a bare python3 lands. FAIL lines and exit 1 on any.
B=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); W=$(cd "$W" && pwd -P)
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
mkdir -p "$W/plain" "$W/tool" "$W/ci/.github/workflows" "$W/fake" "$W/lnk" "$W/ci2/.github/workflows" "$W/ci3/.github/workflows"
git -C "$W/tool" init -q; git -C "$W/ci" init -q; git -C "$W/ci2" init -q; git -C "$W/ci3" init -q
printf '#!/bin/sh\necho REAL\n' > "$W/fake/python3"; chmod +x "$W/fake/python3"; ln -s "$B/python3" "$W/lnk/python3"; mkdir "$W/py314"; ln -s "$(command -v python3.14)" "$W/py314/python3.14"
printf 'jobs:\n  t:\n    steps:\n      - run: python3.14 -m unittest\n' > "$W/ci2/.github/workflows/ci.yml"
printf 'jobs:\n  t:\n    steps:\n      - run: python' > "$W/ci3/.github/workflows/ci.yml"
touch "$W/tool/pyproject.toml"; printf 'jobs:\n  t:\n    steps:\n      - run: python3 -m unittest\n' > "$W/ci/.github/workflows/ci.yml"
PIN=$(cat "$B/../.python-version")
# kills the whole process group: an exec loop keeps one pid, a fork loop does not
tmo() { perl -e 'setpgrp(0, 0); my $p = fork; if (!$p) { exec @ARGV or exit 127 } $SIG{ALRM} = sub { kill "KILL", -$$ }; alarm 5; waitpid($p, 0); exit($? >> 8)' "$@"; }
py() { (cd "$1" && shift && PATH="$B:$W/fake:$PATH" tmo "$@"); }
ok "$(py "$W/plain" python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')" "$PIN" "a bare python3 runs the pinned version"
ok "$(py "$W/plain" python -c 'import sys; print("%d.%d" % sys.version_info[:2])')" "$PIN" "a bare python runs the pinned version"
ok "$(py "$W/plain" python3 -c 'import sys; print("uv" in sys.executable)')" "True" "the pinned version is uv's"
ok "$(echo 'print(7)' | py "$W/plain" python3 -)" "7" "stdin reaches the script"
py "$W/plain" python3 -c 'raise SystemExit(3)'; ok "$?" "3" "the exit code comes back"
ok "$(ls -A "$W/plain")" "" "nothing is written into the folder"
ok "$(py "$W/tool" python3 -c 1)" "REAL" "a repo with its own toolchain keeps its own python3"
ok "$(py "$W/ci" python3 -c 1)" "REAL" "a repo whose CI runs python keeps its own python3"
ok "$(py "$W/ci2" python3 -c 1)" "REAL" "a CI line with python3.14 counts"
ok "$(py "$W/ci3" python3 -c 1)" "REAL" "a CI file ending in python with no newline counts"
ok "$(cd "$W/tool" && tmo env PATH="$B:$W/fake:$W/py314" python -c 1)" "REAL" "python in a toolchain repo falls back to the next python3"
ok "$(AGENTS_PYTHON_SHIM=1 py "$W/plain" python3 -c 1)" "REAL" "a call from inside the shim's own uv run goes to the real python3"
ok "$(cd "$W/tool" && PATH="$B:$W/lnk:$W/fake:$PATH" tmo python3 -c 1)" "REAL" "a symlink to the shim on PATH is skipped"
mkdir "$W/pyenv"; cat > "$W/pyenv/python3" <<'EOF2'
#!/bin/sh
d=$(cd "$(dirname "$0")" && pwd -P)
exec "$(PATH=$(printf %s "$PATH" | tr : '\n' | grep -vx "$d" | paste -sd: -) command -v python3)" "$@"
EOF2
chmod +x "$W/pyenv/python3"
ok "$(cd "$W/tool" && PATH="$B:$W/pyenv:$W/fake:$PATH" tmo python3 -c 1 2>&1)" "REAL" "a pyenv system python3 that searches PATH again never reaches the shim"
ok "$(cd "$W/plain" && AGENTS_PYTHON_SHIM=1 PATH="$B:$W/pyenv:$W/fake:$PATH" tmo python3 -c 1 2>&1)" "REAL" "the marker hand-off never reaches the shim through pyenv"
ok "$(mkdir "$W/gone" && cd "$W/gone" && rmdir "$W/gone" && PATH="$B:$W/fake:$PATH" tmo python3 -c 'print(5)' 2>&1)" "5" "a deleted cwd still runs the pinned python"
rm -rf "$W"
exit $fail
