#!/bin/sh
# Wire a workspace to the shared agent setup in ./agents.
# Usage: agents/wire.sh <workspace-dir>   (a direct child of ~/workspace)
#
# Symlinks the shared files that Claude Code reads by path, and adds the
# SessionStart hook that loads rules.md (a CLAUDE.md @import cannot reach
# outside its own project tree, so the hook is the only way in).
# Workspace-specific files are left alone. Safe to re-run.
set -eu

W=${1:?usage: wire.sh <workspace-dir>}
[ -d "$W" ] || { echo "no such workspace: $W" >&2; exit 1; }
cd "$W"

link() { # link <link-path> <target-relative-to-link-dir>
  rm -rf "$1"
  mkdir -p "$(dirname "$1")"
  ln -s "$2" "$1"
  echo "  $1 -> $2"
}

echo "wiring $W"

for f in pm-job-work-blocks pm-job-work-items pm-job-delivery-plan pm-job-business-specs; do
  link ".claude/references/$f.md" "../../../agents/references/$f.md"
done

link .claude/skills/writing/references ../../../../agents/skills/writing/references

# manual-test: shared runbook + browser scripts; SKILL.md is the workspace's own
# router, so it is only linked when the workspace has not written one.
link .claude/skills/manual-test/references ../../../../agents/skills/manual-test/references
link .claude/skills/manual-test/scripts ../../../../agents/skills/manual-test/scripts
[ -e .claude/skills/manual-test/SKILL.md ] ||
  link .claude/skills/manual-test/SKILL.md ../../../../agents/skills/manual-test/SKILL.md

for f in mermaid-diagrams.md plain-english-example.md tauri-startup-time.md claude-code; do
  link "docs/agents/$f" "../../../agents/docs/$f"
done

python3 - <<'PY'
import json, pathlib
p = pathlib.Path(".claude/settings.json")
d = json.loads(p.read_text()) if p.exists() else {}
d.setdefault("permissions", {})["additionalDirectories"] = sorted(
    set(d.get("permissions", {}).get("additionalDirectories", [])) | {"../agents"})
CAT = 'cat "$CLAUDE_PROJECT_DIR/../agents/rules.md"'
groups = d.setdefault("hooks", {}).setdefault("SessionStart", [])
already = any(h.get("command") == CAT for g in groups for h in g.get("hooks", []))
if not already:
    groups.append({"hooks": [{"type": "command", "command": CAT}]})
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(d, indent=2) + "\n")
print("  .claude/settings.json: SessionStart hook + ../agents in additionalDirectories")
PY

echo "done. Real files still owned by this workspace:"
echo "  CLAUDE.md, .claude/settings*.json, .claude/agents/*.md,"
echo "  .claude/skills/{writing,manual-test}/SKILL.md, workspace-only skills,"
echo "  docs/agents/{doc-rules,pr-workflow}.md, docs/agents/README.md"
