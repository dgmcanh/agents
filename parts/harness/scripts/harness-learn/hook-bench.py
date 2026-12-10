#!/usr/bin/env -S uv run --script
"""Time each hook command in a workspace's .claude/settings.json and settings.local.json, and show what it does on a broken payload or a missing script.

Usage: uv run hook-bench.py <workspace-dir> [runs]
"""

import json
import os
import pathlib
import re
import statistics
import subprocess
import sys
import tempfile
import time

WS = pathlib.Path(sys.argv[1]).resolve()
RUNS = int(sys.argv[2]) if len(sys.argv) > 2 else 15
ENV = dict(os.environ, CLAUDE_PROJECT_DIR=str(WS))
SID = "hook-bench-session"
PAYLOADS = {
    "Read": {"tool_name": "Read", "tool_input": {"file_path": str(WS / "CLAUDE.md")}},
    "Edit": {
        "tool_name": "Edit",
        "tool_input": {"file_path": "/tmp/hook-bench/x.py", "old_string": "a = 1", "new_string": "a = 2"},
    },
    "Write": {
        "tool_name": "Write",
        "tool_input": {"file_path": "/tmp/hook-bench/x.md", "content": "# Title\n\nPlain text.\n"},
    },
    "Bash": {"tool_name": "Bash", "tool_input": {"command": "ls"}, "tool_response": {"stdout": "", "stderr": ""}},
    "Agent": {
        "tool_name": "Agent",
        "tool_input": {"subagent_type": "reviewer", "description": "Review diff", "prompt": "Review."},
    },
    "mcp__claude_ai_Slack__slack_send_message": {
        "tool_name": "mcp__claude_ai_Slack__slack_send_message",
        "tool_input": {"channel_id": "C0", "message": "Plain text."},
    },
    "Stop": {"stop_hook_active": False, "transcript_path": "/nonexistent.jsonl"},
}
BROKEN = {"empty stdin": "", "not JSON": "{oops", "empty object": "{}"}


def run(cmd, stdin):
    t = time.perf_counter()
    p = subprocess.run(
        ["sh", "-c", cmd], check=False, input=stdin, capture_output=True, text=True, env=ENV, cwd=WS, timeout=60
    )
    return (time.perf_counter() - t) * 1000, p.returncode, (p.stderr or p.stdout).strip().replace("\n", " ")[:90]


def matches(matcher, tool):
    return not matcher or re.fullmatch(matcher, tool) is not None


cfg = {}
for f in ("settings.json", "settings.local.json"):  # Handbook writes the local one
    path = WS / ".claude" / f
    for event, groups in (json.loads(path.read_text()).get("hooks", {}) if path.exists() else {}).items():
        cfg.setdefault(event, []).extend(groups)
print(f"{WS.name}: each hook command run {RUNS} times per payload, wall ms (median / max), exit code\n")
for event, groups in cfg.items():
    # only these have a payload here; a Notification hook may play a sound
    if event not in ("PreToolUse", "PostToolUse", "Stop"):
        continue
    for g in groups:
        tools = [
            k
            for k in PAYLOADS
            if (event == "Stop") == (k == "Stop") and (event == "Stop" or matches(g.get("matcher", ""), k))
        ]
        for h in g["hooks"]:
            name = h["command"].split("hooks/")[-1].rstrip('"')
            for tool in tools:
                payload = dict(
                    PAYLOADS[tool],
                    hook_event_name=event,
                    session_id=SID,
                    cwd=str(WS),
                    transcript_path="/nonexistent.jsonl",
                )
                ms, codes = [], set()
                for _ in range(RUNS):
                    m, code, _ = run(h["command"], json.dumps(payload))
                    ms.append(m)
                    codes.add(code)
                print(
                    f"{event:<12}{name:<22}{tool[:28]:<30}{statistics.median(ms):>6.0f} / {max(ms):>4.0f} ms  exit {sorted(codes)}"
                )
            broken = "; ".join(f"{k}: exit {run(h['command'], v)[1]}" for k, v in BROKEN.items())
            print(f"{'':<12}{name:<22}{'broken payloads':<30}{broken}")
nowhere = os.path.join(tempfile.mkdtemp(), "none", "ws")
for c in sorted(
    {
        h["command"]
        for e in cfg.values()
        for g in e
        for h in g["hooks"]
        if re.search(r"\$\{?(CLAUDE_PROJECT_DIR|HOME)\b", h["command"])
    }
):
    p = subprocess.run(
        ["sh", "-c", c],
        check=False,
        input="{}",
        capture_output=True,
        text=True,
        env=dict(ENV, CLAUDE_PROJECT_DIR=nowhere, HOME=nowhere),
    )
    if p.returncode == 2:
        # Handbook writes a gate as `[ -f <script> ] || { printf …; exit 2; }; …`, before D-920 `|| exit 2; …`, refusing on purpose
        gate = re.match(r'\[ -f "[^"]+" \] \|\| (?:exit 2|\{ printf [^;]*; exit 2; \});', c)
        print(f"{'gate, refuses while its script is missing' if gate else 'BLOCKS when its script is missing'}: {c}")
