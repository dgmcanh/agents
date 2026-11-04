#!/bin/sh
# Feeds the comment cap Write cases inside and outside the workspace root; FAIL lines and exit 1 on any.
H=$(cd "$(dirname "$0")/.." && pwd); G=$H/comment-length.py
T=$(mktemp -d); WS=$T/root/ws; mkdir -p "$WS/src" "$WS/node_modules/x" "$T/plugins"
fail=0
ok() { if [ "$1" = "$2" ]; then echo "ok   $3"; else echo "FAIL $3: got '$1' want '$2'"; fail=1; fi; }
pre() { printf '{"hook_event_name":"PreToolUse","tool_name":"Write","tool_input":{"file_path":"%s","content":"%s"}}' "$1" "$2" \
  | CLAUDE_PROJECT_DIR=$WS python3.14 "$G" >/dev/null 2>&1; echo $?; }
LONG='// a\n// b\n// c\nconst x = 1\n'
ok "$(pre "$WS/src/a.py" '# /// script\n# note = \"one\"\n# more = \"two\"\n# last = \"three\"\n# ///\nx = 1\n')" 2 "prose written as TOML keys a script header never holds is refused"
ok "$(pre "$WS/src/a.py" '# /// script\n# dependencies = [\n#   \"this is a paragraph\",\n#   \"of prose in a list\",\n# ]\n# ///\nx = 1\n')" 2 "prose in the dependencies list is refused"
ok "$(pre "$WS/src/a.py" '# /// script\n# [tool.note]\n# a = \"prose one\"\n# b = \"prose two\"\n# ///\nx = 1\n')" 2 "prose in a tool table is refused"
ok "$(pre "$WS/src/a.py" '# /// script\n# requires-python = \">=3.14\"\n# dependencies = [\n#     \"requests>=2.34.2\",\n#     \"pyobjc-framework-Quartz; sys_platform == \x27darwin\x27\",\n# ]\n# ///\nx = 1\n')" 0 "a header with a marker on a dependency passes"
ok "$(pre "$WS/src/a.ts" "$LONG")" 2 "a 3-line comment block in the workspace is refused"
ok "$(pre "$WS/src/a.ts" '// a\n// b\nconst x = 1\n')" 0 "a 2-line block passes"
HDR='# /// script\n# requires-python = \">=3.14\"\n# dependencies = [\n#     \"pyyaml>=6.0.3\",\n# ]\n# ///\n'
ok "$(pre "$WS/src/a.py" "${HDR}\nimport yaml\n")" 0 "a PEP 723 script header passes"
ok "$(pre "$WS/src/a.py" "${HDR}\n# a\n# b\n# c\nimport yaml\n")" 2 "a 3-line prose block after a script header is refused"
ok "$(pre "$WS/src/a.py" '# /// note\n# a\n# b\n# c\n# ///\nx = 1\n')" 2 "prose fenced as another PEP 723 type is refused"
ok "$(pre "$WS/src/a.py" '# /// script\n# this is prose\n# over three\n# lines here\n# ///\nx = 1\n')" 2 "prose fenced as a script header is refused"
ok "$(pre "$WS/src/a.ts" '// /// script\n// a\n// b\n// ///\nconst x = 1\n')" 2 "a script fence in a non-Python file is refused"
ok "$(pre "$WS/src/a.md" "$LONG")" 0 "a non-code file is not gated"
ok "$(pre "$WS/node_modules/x/a.ts" "$LONG")" 0 "node_modules is not gated"
ok "$(pre "$WS/pkg/dist-lambda/index.mjs" "$LONG")" 0 "a dist-* build output folder is not gated"
ok "$(pre "$T/plugins/a.tsx" "$LONG")" 0 "a file outside the workspace root is not gated"
ok "$(echo 'not json' | python3.14 "$G" 2>/dev/null; echo $?)" 0 "bad input fails open"
S="cl-test-$$"
said=$(printf '{"session_id":"%s","hook_event_name":"PreToolUse","tool_name":"Read","tool_input":{"file_path":"%s"}}' "$S" "$WS/src/a.ts" | CLAUDE_PROJECT_DIR=$WS python3.14 "$G")
ok "$(printf '%s' "$said" | grep -c 'argument object')" 1 "the once-per-session reminder carries the whole rule"
rm -f "${TMPDIR:-/tmp}/claude-comment-cap-$(printf '%s' "$S" | tr -cd '[:alnum:]_')"
rm -rf "$T"; exit $fail
