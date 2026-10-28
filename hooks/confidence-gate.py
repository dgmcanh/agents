#!/usr/bin/env -S uv run --script
"""Confidence gate: a reply that ends a turn with no `**Confidence:** NN — <check>` line, or with NN under 85, is sent back, once per turn.
These pass: a subagent report, a turn this gate already sent back, and any error in the hook itself."""

import json, os, re, sys, tempfile

DOC_PATH = "docs/agents/confidence.md"
BAR = 85
LINE = re.compile(
    r"^[\s>*_-]*confidence[*_]*\s*:[\s*_]*(\d{1,3})(?:\s*/\s*100)?(?!\d|[.,]\d|\s*/)(?=[*_% \t]*[—–-]+[ \t]*\S)",
    re.I | re.M,
)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[^\n]*$", re.M | re.S)


def tool_result(d):
    c = d.get("message", {}).get("content")
    return isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c)


def stop_feedback(d):
    c = d.get("message", {}).get("content")
    return d.get("isMeta") and isinstance(c, str) and c.startswith("Stop hook feedback")


def turn(path, tail=4_000_000):
    """The text written after the last tool result or Stop hook feedback, and the uuid of the prompt that started the turn.
    Reads the last `tail` bytes, and the whole file when the prompt is further back."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            start = max(0, f.tell() - tail) if tail else 0
            f.seek(start)
            lines = f.read().decode("utf-8", "replace").split("\n")
    except OSError:
        return "", ""
    parts, done = [], False
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") == "assistant" and not done:
            blocks = d.get("message", {}).get("content") or []
            parts += [b.get("text", "") for b in reversed(blocks) if isinstance(b, dict) and b.get("type") == "text"]
        elif stop_feedback(d) and parts:
            done = True
        elif d.get("type") == "user" and not d.get("isMeta"):
            done = True
            if not tool_result(d):
                return "\n".join(reversed(parts)), d.get("uuid", "")
    return turn(path, None) if start else ("\n".join(reversed(parts)), "")


def sent_back_before(session, key):
    """True when this gate already sent this turn back; records the turn otherwise."""
    folder = os.path.join(tempfile.gettempdir(), "claude-confidence-gate")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, re.sub(r"[^\w-]", "_", session or "none"))
    try:
        if open(path).read() == key:
            return True
    except OSError:
        pass
    open(path, "w").write(key)
    return False


def main():
    data = json.load(sys.stdin)
    if data.get("hook_event_name") != "Stop":
        return 0
    reply, key = turn(data.get("transcript_path", ""))
    reply = data.get("last_assistant_message") or reply  # the transcript can lag the final reply at Stop
    scores = [int(m) for m in LINE.findall(FENCE.sub("", reply)) if int(m) <= 100]
    if not reply.strip() or (scores and scores[-1] >= BAR):
        return 0
    if sent_back_before(data.get("session_id"), key):
        return 0
    if scores:
        reason = (
            f'The confidence line scores {scores[-1]}, under {BAR}. Per {DOC_PATH}, "What a low score triggers": '
            "run the check that raises it, then end with the answer line and the new score. Only when the check is out "
            "of reach, name the blocker and the check that would raise it; a check you could run now is never a blocker. "
            "Meet any other Stop hook reason first."
        )
    else:
        reason = (
            "End the reply with the confidence line, `**Confidence:** NN — <the check behind it>`, per "
            f"{DOC_PATH}: repeat the reply's answer line, then add the line. Meet any other Stop hook reason first. "
            f"A score under {BAR} runs the check that raises it first."
        )
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
