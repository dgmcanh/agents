#!/usr/bin/env python3
"""Confidence gate: a reply that ends a turn with no `**Confidence:** NN — <check>` line is sent back, once per turn.
These pass: a subagent report, a turn this gate already sent back, and any error in the hook itself."""
import json, os, re, sys, tempfile

DOC_PATH = "docs/agents/confidence.md"
LINE = re.compile(r"^[\s>*_-]*confidence[*_]*\s*:[\s*_]*(\d{1,3})(?:\s*/\s*100)?(?!\d|[.,]\d|\s*/)(?=[*_% \t]*[—–-]+[ \t]*\S)", re.I | re.M)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[^\n]*$", re.M | re.S)


def tool_result(d):
    c = d.get("message", {}).get("content")
    return isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c)


def stop_feedback(d):
    c = d.get("message", {}).get("content")
    return d.get("isMeta") and isinstance(c, str) and c.startswith("Stop hook feedback")


def turn(path):
    """The text written after the last tool result or Stop hook feedback, and the uuid of the prompt that started the turn."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4_000_000))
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
    return "\n".join(reversed(parts)), ""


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
    if not reply.strip() or any(int(m) <= 100 for m in LINE.findall(FENCE.sub("", reply))):
        return 0
    if sent_back_before(data.get("session_id"), key):
        return 0
    reason = ("End the reply with the confidence line, `**Confidence:** NN — <the check behind it>`, per "
              f"{DOC_PATH}: repeat the reply's answer line, then add the line. Meet any other Stop hook reason first.")
    print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
