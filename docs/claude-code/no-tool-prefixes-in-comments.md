---
type: Finding
---
# No tool/plugin prefixes in comments or output

This page explains why Claude Code kept writing `// ponytail: ...` prefixes in code comments even though a rule forbade it, and the source-level fix that stops it. Follow it to reproduce or re-apply the fix.

## The rule

Agents, subagents, and plugins (ponytail, caveman, cavecrew, and any other) must never prefix anything they write with a tool or plugin name. This covers code comments, code, docs, PR text, and commit messages.

- Wrong: `// ponytail: main + ITB chunks are known-large (~4MB); raise the limit`
- Right: `// main + ITB chunks are known-large (~4MB); raise the limit`

The comment content stands on its own. The prefix is noise, leaks the tooling into the codebase, and reads as written by a bot.

## Why it kept happening

The rule lived in `CLAUDE.md` and in Claude's memory, but those are passive text. The ponytail plugin re-injects its own instruction ("Mark deliberate simplifications with a `ponytail:` comment") as an active instruction on every session, through a `SessionStart` hook. A live injected instruction outranks passive project text, so the prefix kept coming back no matter what `CLAUDE.md` said.

Load path: the `SessionStart` hook runs `hooks/ponytail-activate.js`, which calls `getPonytailInstructions()` in `hooks/ponytail-instructions.js`, which reads the rule text from `skills/ponytail/SKILL.md`. The string inside `ponytail-instructions.js` is only a fallback used if that file cannot be read.

## The fix

Edit the ponytail rule at its source so the injected instruction itself says "no prefix". Change all four spots (two plugin trees, SKILL.md plus the fallback string in each):

- `~/.claude/plugins/cache/ponytail/ponytail/<version>/skills/ponytail/SKILL.md`
- `~/.claude/plugins/marketplaces/ponytail/skills/ponytail/SKILL.md`
- the fallback string in both trees' `hooks/ponytail-instructions.js`

Rewrite the "Mark deliberate simplifications with a `ponytail:` comment" line to: "Mark deliberate simplifications with a plain code comment, never a tool/plugin-name prefix; write the substance directly."

`SKILL.md` is what the hook actually loads, so it is the one that matters; the `.js` fallback is edited for consistency.

## Verify

Run the instruction builder and check the emitted rule line no longer contains a `ponytail:` prefix instruction:

```bash
node -e "const {getPonytailInstructions}=require(process.env.HOME+'/.claude/plugins/marketplaces/ponytail/hooks/ponytail-instructions.js'); console.log(getPonytailInstructions('full').split('\n').find(l=>l.includes('simplification')))"
```

The change takes effect at the next session start (the hook re-runs then).

## Caveat

A ponytail plugin update overwrites these files, and the version folder under `cache/` changes with the version. If the `ponytail:` prefix reappears in comments, re-apply the same edits. Find the spots with:

```bash
grep -rn "ponytail:\` comment" ~/.claude/plugins
```
