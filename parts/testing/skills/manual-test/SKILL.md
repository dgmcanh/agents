---
name: manual-test
description: >-
  The gate every code change passes before hand-back: run it by hand, prove it does the job and broke no
  neighbour, and write the run record. Load it when you finish changing code, before you report done, commit,
  open or update a PR, when planning a test run, when a check needs a real browser, and on "test properly",
  "make sure all works", "do the manual test", "run the related e2e suites". Not for choosing cases
  (`test-design`) or checking someone else's claim (`claim-verify`).
---

# Manual test

**No coding change is handed back untested.** You drive it yourself, on the running system, and you drive the features around it as well; the runbook owns the gate and what the run must answer.

## Where the rules live

| You need | Read |
| --- | --- |
| The gate, the phases, what counts as evidence, the write-back, the checklist | [references/workflow.md](references/workflow.md) — the runbook, owner of all of it |
| Which cases to write, at any layer — a unit test, a test for a bug fix, a test plan: the rules behind them, the edge-case techniques, the expected values, the cases never written | the [`test-design`](../test-design/SKILL.md) skill |
| A check that needs a real browser (UI screenshots, clicking a real page, an unpacked MV3 extension) | [references/browser.md](references/browser.md) — `agent-browser`, the session rule, evidence capture, what still needs the user's own screen, and the teardown |
| A change a person will look at or use — a component, a page, a style, a transition: can they do their task on it, and does it look right before the user sees it | the [`ui-check`](../../../testing/skills/ui-check/SKILL.md) skill — the task walk, the geometry probe, the frame capture, the screenshot read, the matrix of modes, and what only a real phone can prove |
| A check inside a Tauri app's webview (its pages, buttons, forms, windows made at runtime) | [references/tauri-app.md](references/tauri-app.md) — the feature-gated drive socket, Playwright-shaped specs on the real WKWebView, no pointer and no focus steal, and what still belongs to the pointer |
| A check on a native macOS window (a hover, a click, full screen, a transition, what AppKit built) — a Tauri app's native shell too: menus, traffic lights, window placement, full screen | [references/macos-app.md](references/macos-app.md) — the trusted pointer driver and its grant, capture by window id, pixel sampling, frame tables from a recording, the in-app probe |
| The suite and build commands for a repo | that repo's own `CLAUDE.md` / `AGENTS.md` |
| Where the run record, the evidence and the learnings get written | [references/workflow.md](references/workflow.md), Phase 3 |
| When the run happens around handing in a change, and what a pull request says about it | `~/.claude/parts/contributing/docs/contributing.md` |

Load the `test-design` skill before you write the first case, and read the runbook before you run it. The runbook owns the phases, what counts as evidence, what blocks a hand-off and the checklist.

## Drive mode: the human's words pick the tools

The human's prompt decides whether a run may touch the screen; nothing else does.

- **Default — assume the human is at the machine.** Only drives that steal nothing run: a webview or browser drive, sockets, files, CLIs, and `screencapture -l` by window id. No pointer, no keyboard, no focus steal, no full screen, no permission prompts.
- **A scratch `HOME` never reaches the macOS keychain.** macOS finds the login keychain through `$HOME`, so `claude`, or git's keychain helper, run under a scratch `HOME` opens a "Keychain Not Found" dialog on the human's screen ([claude-code #100600](https://github.com/anthropics/claude-code/issues/100600)). Put a fake `claude` first on the `PATH`, give git `GIT_CONFIG_NOSYSTEM=1`, or run the real tool with the real `HOME`.
- **A scratch `HOME` leaves `CLAUDE_CONFIG_DIR` pointing at the real config folder.** A session on a second Claude account passes it to every subagent and script it starts, so a script that reads it writes the real folder under any `HOME`. Unset it for the run: `env -u CLAUDE_CONFIG_DIR`.
- **The human hands the machine over** — "I'm not using the machine", "you have full control", "screen is yours", or they ask for a check only the pointer can do. The pointer paths open: the macos-app.md driver, full screen, native menus, grant prompts. Check the idle clock before each burst anyway (macos-app.md, "Check the user is away before each pointer burst"), and the hand-over lasts for that run alone.
- **The human comes back** — input activity resets the idle clock mid-burst: stop the pointer work at once, fall back to the default, and name what was left undriven.
