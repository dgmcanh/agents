---
name: manual-test
description: The gate every coding change passes before it is handed back — run it by hand, prove it does the task's job, prove it broke none of the features around it, write the run record and evidence where the runbook says. Load it the moment you finish writing or changing code and before you report the work done, commit it, open or update a pull request, or ask for a review. Also load it when planning how to test a change, when asked whether a change you made works, when a check needs a real browser, and when the user says "test properly", "make sure all works", "do the manual test", or "run the related e2e suites". Not for choosing the cases — the `test-design` skill owns that — and not for proving a claim someone else handed you — the `claim-verify` skill owns that.
---

# Manual test

**No coding change is handed back untested.** A diff that compiles and a suite that is green say nothing about whether the change does the job the task asked for. You drive it yourself, on the running system, and you drive the features around it as well.

The run has to answer these questions, every time:

1. **Does the change do what the task asked?** The pass path and the reject path, both against the running system.
2. **Did it break anything next to it?** Every feature that shares the function, endpoint, component, query, table, event, config key or shared package you touched.

## Where the rules live

| You need | Read |
| --- | --- |
| The gate, the phases, what counts as evidence, the write-back, the checklist | [references/workflow.md](references/workflow.md) — the runbook, owner of all of it |
| Which cases to write, at any layer — a unit test, a test for a bug fix, a test plan: the rules behind them, the edge-case techniques, the expected values, the cases never written | the [`test-design`](../test-design/SKILL.md) skill |
| A check that needs a real browser (UI screenshots, clicking a real page, an unpacked MV3 extension) | [references/browser.md](references/browser.md) — `agent-browser`, the session rule, evidence capture, what still needs the user's own screen, and the teardown |
| A change a person will look at — a component, a page, a style, a transition: does it look right before the user sees it | the [`ui-check`](../ui-check/SKILL.md) skill — the look pass: the geometry probe, the frame capture, the screenshot read, the matrix of modes, and what only a real phone can prove |
| A check inside a Tauri app's webview (its pages, buttons, forms, windows made at runtime) | [references/tauri-app.md](references/tauri-app.md) — the feature-gated drive socket, Playwright-shaped specs on the real WKWebView, no pointer and no focus steal, and what still belongs to the pointer |
| A check on a native macOS window (a hover, a click, full screen, a transition, what AppKit built) — a Tauri app's native shell too: menus, traffic lights, window placement, full screen | [references/macos-app.md](references/macos-app.md) — the trusted pointer driver and its grant, capture by window id, pixel sampling, frame tables from a recording, the in-app probe |
| The suite and build commands for a repo | that repo's own `CLAUDE.md` / `AGENTS.md` |
| Where the run record, the evidence and the learnings get written | [references/workflow.md](references/workflow.md), Phase 3 |
| What the pull request says about the run, and when the run happens around it | `.claude/docs/pr-workflow.md` |

Load the `test-design` skill before you write the first case, and read the runbook before you run it. The runbook owns the phases, what counts as evidence, what blocks a hand-off and the checklist.

## Drive mode: the human's words pick the tools

The human's prompt decides whether a run may touch the screen; nothing else does.

- **Default — assume the human is at the machine.** Only drives that steal nothing run: a webview or browser drive, sockets, files, CLIs, and `screencapture -l` by window id. No pointer, no keyboard, no focus steal, no full screen, no permission prompts.
- **The human hands the machine over** — "I'm not using the machine", "you have full control", "screen is yours", or they ask for a check only the pointer can do. The pointer paths open: the macos-app.md driver, full screen, native menus, grant prompts. Check the idle clock before each burst anyway (macos-app.md, "Check the user is away before each pointer burst"), and the hand-over lasts for that run alone.
- **The human comes back** — input activity resets the idle clock mid-burst: stop the pointer work at once, fall back to the default, and name what was left undriven.
