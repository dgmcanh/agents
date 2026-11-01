#!/usr/bin/env -S uv run --script
"""PostToolUse: once the main context passes 60 % of the window, add a note to park and rebirth, once per 100k step.
The model cannot see its own usage, so the park skill's threshold needs this to fire at all."""

import json, os, re, sys, tempfile

# shortcut: assumes the 1M window every main-session model here runs on; read it from the payload once a hook gets it
WINDOW = 1_000_000
LINE = 0.60
STEP = 100_000
TAIL = 4 * 1024 * 1024


def last_used(path):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - TAIL))
        lines = f.read().splitlines()
    for raw in reversed(lines):
        if b'"usage"' not in raw:
            continue
        try:
            e = json.loads(raw)
        except ValueError:
            continue
        u = (e.get("message") or {}).get("usage") if isinstance(e.get("message"), dict) else None
        if e.get("type") == "assistant" and u and not e.get("isSidechain"):
            return sum(u.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    return None


def main():
    data = json.load(sys.stdin)
    if data.get("agent_id") or not data.get("transcript_path"):
        return 0
    used = last_used(data["transcript_path"])
    marker = os.path.join(
        tempfile.gettempdir(), "claude-context-watch-%s" % re.sub(r"\W", "", data.get("session_id", ""))
    )
    if not used or used < WINDOW * LINE:
        # a drop below the line, after a compaction, re-arms the note for the next climb
        if os.path.exists(marker):
            os.remove(marker)
        return 0
    step = used // STEP
    try:
        if int(open(marker).read() or 0) >= step:
            return 0
    except OSError, ValueError:
        pass
    with open(marker, "w") as f:
        f.write(str(step))
    pct = round(100 * used / WINDOW)
    note = (
        f"Context is at {pct} % of the window ({used} tokens), past the 60 % handover line. At the next clean stop, park "
        "and rebirth: the park skill, references/rebirth.md. Finish only the step in hand first."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
