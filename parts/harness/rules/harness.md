# Changing and learning the harness itself: its skills, the skill lint, the evals and the lesson pass

- **A lesson about how agents work is fixed by the session that meets it, with no ask.** The lesson is what would have saved this session a round: a gate that refused a call its rule does not ban, the gate that checks your own turn included, a skill that did not load when its job came up, a rule you broke that a gate, the tester or the reviewer caught, the user correcting how you work, a trap hit a second time. Run the pass in `~/.handbook/parts/harness/docs/harness-lesson.md` yourself, at once when the lesson blocks the item in hand and otherwise before you report; the reply names each change with its commit, and never asks "do you want me to fix the hook?". A subagent reports the lesson to its caller instead.

## Where a new rule goes

Before you write a rule, a skill or a reference doc, test it once: does it name a repository, a service, a tracker, a project key, a local env, a board, a vendor, or a language stack that belongs to one workspace only?

- **No** — it goes in a part of the `agents` source, which every workspace with that part on loads once `handbook apply` writes it: a standing rule in the part's `rules/`, a doc runbook in its `docs/`, a shared skill in its `skills/`, a reference file under that skill's own `references/`.
- **Yes** — it goes in a part of that workspace's own source, or in its own `CLAUDE.md` or `docs/`.
- **A part never names a project.** A rule about one project goes in that project's own agent file, or in the workspace `CLAUDE.md` where the project has none, and the part states the rule with no project in it. The one exception is a workspace on a team's repositories, whose agent files are the team's: the parts of its own source may name any repository in it.
- **Every part is a tool part or a workflow.** A tool part teaches one tool, sits in its source's `parts/tools.toml` with the words that name that tool, and names only the library tool parts it needs, those that bring nothing the model reads. A tool with nothing to teach and no code to share gets no part, and any part may name it. Every other part is a workflow: it names only the parts in its `needs`, which point one way and never form a loop, and it calls a tool one workspace lacks by its role: `[roles]` in `parts/tools.toml` lists each role with the words that name it, the part that fills it `provides` it, and a part of either kind that says those words has the role in its `needs`, as `"?<role>"` where it works without one. `uv run ~/.handbook/parts/harness/scripts/part-independence.py <each source's parts dir>` lists each line that breaks this.

**One owner, one wording: never copy a rule into more than one file.** A workspace file that bends a shared rule states only the bend and names the rule it bends.

**Load the `writing` skill before you write or edit a rule file** — this file, a workspace `CLAUDE.md`, `~/.handbook/parts/writing/docs/doc-rules.md`, a `SKILL.md`, a hook's message. Its `references/rules-for-agents.md` owns how a rule is written, gated and sized.
