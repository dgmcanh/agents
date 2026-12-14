---
type: Development Plan
---
# Decision log — agents

This page is the dated record of the rulings on the harness parts that no part's own decision log holds. Each line names its ruling file on the alteos work board, under `.workspace/board/artifacts/agents/chore/`.

- **2026-12-15**: Before a pull request opens, only the fresh reviewer is required; the fresh prover runs while the PR is open and gates `done`, as `definition-of-done.md` says (ruled by the agent, `pr-gate-second-prover/evidence/ruling-prover-after-pr-open.md`).
- **2026-12-15**: `clean-merged` keeps refusing a worktree with an ignored `output/` folder; `output` stays out of `REBUILT`, since it also hides hand-run ops SQL (ruled by the agent, `rebuilt-test-output/evidence/ruling-keep-refusing-output.md`).
- **2026-12-15**: A fuzz or generated-input probe of agent tooling runs under `parts/harness/scripts/memcap.py`, named by the reviewer brief of `harness-change` step 5, since macOS bounds no process's memory (ruled by the agent, `fuzz-memory-watchdog/evidence/ruling-memcap-in-harness.md`).
- **2026-12-15**: The user's "only fix the issue" ruling on DPT-12854 is kept as a workspace memory, not a shared rule, since its eval already passes on the live rules (ruled by the agent, `lesson-minimal-fix-keeps-behaviour/evidence/ruling-memory-not-rule.md`).
- **2026-12-15**: The skill-block-name lesson closes with no rule change: one sighting, fixed at its source (ruled by the agent, `lesson-skill-block-name/evidence/ruling-no-second-sighting.md`).
