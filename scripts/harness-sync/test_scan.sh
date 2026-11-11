#!/bin/sh
# Runs `scan.py` over scratch workspaces; FAIL lines and exit 1 on any.
S=$(cd "$(dirname "$0")" && pwd)/scan.py
T=$(mktemp -d); R=$T/root; P=$T/projects
fail=0
has() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "ok   $2"; else echo "FAIL $2: no line matching '$1'"; fail=1; fi; }
hasnt() { if printf '%s\n' "$OUT" | grep -Eq "$1"; then echo "FAIL $2: a line matches '$1'"; fail=1; else echo "ok   $2"; fi; }
put() { mkdir -p "$(dirname "$1")"; printf '%s\n' "$2" > "$1"; }

for s in shared unwired; do put "$R/agents/skills/$s/SKILL.md" "a shared skill"; done
for w in alpha self; do
  put "$R/$w/CLAUDE.md" "# $w
@../agents/rules.md"
  mkdir -p "$R/$w/.claude/skills" "$R/$w/source/$w-repo"
  ln -s ../../../agents/skills/shared "$R/$w/.claude/skills/shared"
  put "$R/$w/.claude/skills/both/SKILL.md" "in both"
done
ln -s ../../../agents/skills/unwired "$R/alpha/.claude/skills/unwired"
ln -s ../../../agents/skills/gone "$R/alpha/.claude/skills/gone"
put "$R/self/.claude/skills/self-only/SKILL.md" "Generic too."
put "$R/self/.claude/skills/shared-copy/SKILL.md" "own copy of a shared skill"
put "$R/agents/skills/shared-copy/SKILL.md" "the shared one"
put "$R/agents/docs/base.md" "the shared base"
put "$R/self/.claude/docs/base.md" "Read ../agents/docs/base.md first; this adds the deltas."
put "$R/agents/skills/router/references/r.md" "shared references"
put "$R/self/.claude/skills/router/SKILL.md" "the workspace router"
ln -s ../../../../agents/skills/router/references "$R/self/.claude/skills/router/references"
ln -s ../../../agents/skills/shared-copy "$R/alpha/.claude/skills/shared-copy"
put "$R/alpha/.claude/skills/names-ticket/SKILL.md" "Branch as DPT-1234."
put "$R/alpha/.claude/skills/drafting-mail/SKILL.md" "Not a draft."
put "$R/alpha/.claude/skills/draft/SKILL.md" "a draft"

put "$R/alpha/.claude/skills/names-repo/SKILL.md" "Run it in source/alpha-repo first."
put "$R/alpha/.claude/skills/names-none/SKILL.md" "Generic steps."
put "$R/alpha/.claude/skills/names-none/references/more.md" "Run the self-test before you hand back."
ln -s gone.md "$R/alpha/.claude/skills/names-none/broken.md"
put "$R/alpha/.claude/skills/names-none/draft/notes.md" "Only for the self workspace."
put "$R/alpha/.claude/rules/notes.txt" "not a rule"
put "$R/alpha/.claude/skills/names-key/SKILL.md" "File it under DPT."
put "$R/alpha/.claude/skills/draft-wip/SKILL.md" "half done"
mkdir -p "$R/alpha/tools/alpha-tool"
put "$R/alpha/.claude/skills/names-tool/SKILL.md" "Start alpha-tool first."
put "$R/alpha/.claude/rules/rule-only.md" "a rule"
put "$R/alpha/.claude/docs/doc-only.md" "a doc"
put "$R/alpha/.claude/docs/dir-only/x.md" "a doc in a folder"
put "$R/alpha/.claude/settings.json" '{"hooks": {}, "budget": 0.02}'
put "$R/self/.claude/settings.json" '{"hooks": {}}'
put "$R/lone/CLAUDE.md" "# not wired"
put "$R/lone/.claude/skills/lone-skill/SKILL.md" "never imports the rules"
for w in alpha self; do
  M=$P/$(cd "$R/$w" && pwd -P | sed 's#[/.]#-#g')/memory
  put "$M/MEMORY.md" "- index"
done
put "$P/$(cd "$R/alpha" && pwd -P | sed 's#[/.]#-#g')/memory/note-self.md" "Seen in the self workspace too."

OUT=$(uv run "$S" --root "$R" --projects "$P" --name alpha=DPT,sbox)
echo "$OUT" | sed 's/^/     | /'
has '^alpha	skill	names-repo	.*	alpha-repo	stays$' "a skill naming a repo of its workspace is listed with the name and stays"
has '^alpha	skill	names-none	.*	-	\.\./agents/skills$' "a skill naming nothing is proposed for ../agents, and self-test is not the workspace self"
has '^alpha	skill	names-key	.*	DPT	stays$' "a name given with --name is found"
hasnt '	both	' "a skill both workspaces hold is not listed"
hasnt '	shared	' "a skill linked from ../agents is not listed"
hasnt 'lone' "a folder whose CLAUDE.md lacks the import is not a workspace"
hasnt '	draft(-wip)?	' "a draft path is skipped"
has '^alpha	skill	drafting-mail	' "a name that only starts with the word draft is listed"
has '^alpha	skill	names-ticket	.*	DPT	stays$' "a tracker key followed by its number is found"
has '^self	shadows shared	shared-copy	' "a workspace's own copy of a shared item is listed"
hasnt '^self	.*	base\.md	' "a workspace file that reads the shared one as its base is a delta, not a shadow"
hasnt '^self	.*	router	' "a workspace skill folder holding links into the shared one is a delta, not a shadow"
has '^alpha	rule	rule-only	.*	-	rules\.md$' "a .claude/rules file only one workspace holds is listed"
has '^alpha	doc	doc-only\.md	.*	-	\.\./agents/docs$' "a .claude/docs file only one workspace holds is listed"
has '^alpha	doc	dir-only	' "a .claude/docs folder only one workspace holds is listed"
has '^alpha	memory	note-self	/.*/memory/note-self\.md	self	stays$' "a memory note is listed with the names in its body, at its full path"
put "$P/$(cd "$R/alpha" && pwd -P | sed 's#[/.]#-#g')/memory/note-plain.md" "Generic learning."
OUT=$(uv run "$S" --root "$R" --projects "$P")
has '^alpha	memory	note-plain	.*	-	rules\.md or a skill$' "a memory note naming nothing is proposed for rules.md or a skill"
hasnt '	MEMORY' "the memory index is not a note"
put "$T/projects2/$(cd "$R/alpha" && pwd -P | sed 's#[/.]#-#g')/memory/note-other.md" "Generic learning of another account."
OUT=$(uv run "$S" --root "$R" --projects "$P" --projects "$T/projects2")
has '^alpha	memory	note-other	' "a memory note of a second account's projects folder is listed"
has '^alpha	memory	note-plain	' "the first account's notes stay listed beside it"
put "$T/cfg/projects/$(cd "$R/alpha" && pwd -P | sed 's#[/.]#-#g')/memory/note-cfg.md" "Generic learning of a config dir outside the home."
OUT=$(HOME=$T/nohome CLAUDE_CONFIG_DIR=$T/cfg uv run "$S" --root "$R")
has '^alpha	memory	note-cfg	' "with no --projects, the projects folder of CLAUDE_CONFIG_DIR is read"
hasnt '	notes' "a file under rules that is not markdown is not a rule"
has '^alpha	setting	budget	.*	-	wire\.sh$' "a settings key only one workspace sets is listed"
hasnt '	setting	hooks	' "a settings key both set is not listed"
has '^self	not wired	unwired	' "a shared skill a workspace does not link is listed for it"
hasnt '^alpha	not wired	unwired' "a shared skill a workspace links is not listed as not wired"
has '^alpha	stale link	gone	' "a link to a removed shared item is listed"
has '^alpha	skill	names-tool	.*	-	\.\./agents/skills$' "a folder outside source/ is not a name by default"
OUT=$(uv run "$S" --root "$R" --projects "$P" --name alpha=KEY,)
has '^alpha	skill	names-none	.*	-	\.\./agents/skills$' "an empty name from a trailing comma matches nothing"
OUT=$(uv run "$S" --root "$R" --projects "$P" --repos-in source,tools)
has '^alpha	skill	names-tool	.*	alpha-tool	stays$' "the folders under each --repos-in folder are names"
OUT=$(uv run "$S" --root "$R" --projects "$P" --for self)
has '^alpha	skill	names-none	' "run for a workspace, it lists what another holds and that one lacks"
has '^self	not wired	unwired	' "run for a workspace, it lists that workspace's not-wired shared items"
hasnt 'self-only' "run for a workspace, it leaves out what that workspace already holds"
hasnt 'stale link' "run for a workspace, another workspace's stale link is left out"
OUT=$(uv run "$S" --root "$R" --projects "$P" --for alpha)
has '^self	skill	self-only	' "run from the other side, the other workspace's generic item is listed"
hasnt 'names-none' "run from the other side, its own item is left out"
if uv run "$S" --root "$R" --projects "$P" --for lone >/dev/null 2>&1; then echo "FAIL --for a folder that is not wired exits 0"; fail=1; else echo "ok   --for a folder that is not wired is refused"; fi
put "$R/self/.claude/settings.json" '[1]'
if uv run "$S" --root "$R" --projects "$P" >/dev/null; then echo "ok   a settings file that is not an object does not stop the scan"; else echo "FAIL a settings file that is not an object stops the scan"; fail=1; fi
rm -rf "$T"
exit $fail
