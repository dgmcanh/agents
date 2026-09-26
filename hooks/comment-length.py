#!/usr/bin/env python3
"""PreToolUse guard: refuses a comment block over two lines, or one very long comment line.

Says the cap once per session, the first time an agent touches a code file, so the rule is in
context before the writing rather than after. Fails open on any internal error: a bug here must
never wedge a session.
"""
import json, os, re, sys, tempfile

CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|py|go|java|rb|rs|c|h|cc|cpp|cs|php|sh|zsh|sql|tf)$")
LIMIT = 2
# One line can carry a paragraph, so cap its width too. Generous: a real one-liner fits.
WIDTH = 160


def is_comment(line, in_block):
    """(is a comment line, still inside a block) for one stripped line."""
    if in_block:
        return True, "*/" not in line
    if line.startswith("/*"):
        return True, "*/" not in line
    if line.startswith(("//", "#", "--")) and not line.startswith("#!"):
        return True, False
    return False, False


MARKER = re.compile(r"^[/*#\-\s]+")


def is_tag_block(lines):
    """A block whose content is only @tags — a machine-read header, not prose."""
    body = [MARKER.sub("", l).strip() for l in lines]
    body = [l for l in body if l and l != "*/"]
    return bool(body) and all(l.startswith("@") for l in body)


def worst(text):
    """(longest comment run, longest comment line) in text."""
    longest = widest = 0
    block, in_block = [], False

    def flush(acc, best):
        # A machine-read tag header is neither prose nor code, so it is not capped.
        return best if is_tag_block(acc) else max(best, len(acc))

    for raw in text.splitlines():
        line = raw.strip()
        commented, in_block = is_comment(line, in_block)
        if commented:
            block.append(line)
            widest = max(widest, len(line))
        else:
            longest = flush(block, longest)
            block = []
    return flush(block, longest), widest


REMINDER = (
    "Comment cap in this workspace, enforced on every write to a code file: at most two comment "
    "lines in a row, delimiters counted, so `/** one line */` or two `//` lines; no comment line "
    "over %d characters. Reasoning that needs a paragraph goes in the doc or the pull request."
) % WIDTH


def remind_once(session_id):
    """The cap, once per session, before the first code file is written rather than after."""
    marker = os.path.join(tempfile.gettempdir(), "claude-comment-cap-%s" % re.sub(r"\W", "", session_id))
    if os.path.exists(marker):
        return
    open(marker, "w").close()
    ctx = {"hookEventName": "PreToolUse", "additionalContext": REMINDER}
    print(json.dumps({"hookSpecificOutput": ctx}))


def main():
    data = json.load(sys.stdin)
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path", "")
    if not CODE.search(path):
        return 0

    written = [ti.get("content", ""), ti.get("new_string", "")]
    written += [e.get("new_string", "") for e in (ti.get("edits") or [])]
    measured = [worst(t) for t in written if t]
    if not measured:
        # a Read, or a write with nothing in it: the reminder is the whole point of the call
        remind_once(data.get("session_id", ""))
        return 0
    lines = max(m[0] for m in measured)
    width = max(m[1] for m in measured)

    if lines > LIMIT:
        print(
            f"{path}: refused — a comment block of {lines} lines. The cap is {LIMIT}, and a JSDoc "
            f"or TSDoc block counts, delimiters included — a compliant block is one line, "
            f"`/** like this */`, or two `//` lines. Cut it to that, naming the gotcha, or delete it and "
            f"let the code say it. Reasoning that needs a paragraph goes in the doc or the pull "
            f"request, never the code. Keeping a pre-existing block you are not changing is fine — "
            f"re-send the edit so the block sits outside new_string.",
            file=sys.stderr,
        )
        return 2
    if width > WIDTH:
        print(
            f"{path}: refused — a comment line of {width} characters. The cap is {WIDTH}. "
            f"One long line is a paragraph with the newlines removed; say the one thing or drop it.",
            file=sys.stderr,
        )
        return 2
    remind_once(data.get("session_id", ""))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
