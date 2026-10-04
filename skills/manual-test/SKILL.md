---
name: manual-test
description: Every testing rule this workspace has, and the gate every coding change passes before it is handed back — run it by hand, prove it does the task's job, prove it broke none of the features around it, write the evidence back to docs. Load it the moment you finish writing or changing code and before you report the work done, commit it, open or update a pull request, or ask for a review. Also load it when planning how to test a change, when writing test cases or a test plan, when asked whether a change you made works, and when a check needs a real browser.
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
| A check that needs a real browser (UI screenshots, clicking a real page, an unpacked MV3 extension) | [references/browser.md](references/browser.md) — `agent-browser`, the session rule, evidence capture, what still needs the user's own screen, and the teardown |
| A check inside a Tauri app's webview (its pages, buttons, forms, windows made at runtime) | [references/tauri-app.md](references/tauri-app.md) — the feature-gated drive socket, Playwright-shaped specs on the real WKWebView, no pointer and no focus steal, and what still belongs to the pointer |
| A check on a native macOS window (a hover, a click, full screen, a transition, what AppKit built) — a Tauri app's native shell too: menus, traffic lights, window placement, full screen | [references/macos-app.md](references/macos-app.md) — the trusted pointer driver and its grant, capture by window id, pixel sampling, frame tables from a recording, the in-app probe |
| The suite and build commands for a repo | that repo's own `CLAUDE.md` / `AGENTS.md` |
| Where the cases, evidence and artifacts get written | `docs/agents/doc-rules.md` |
| What the pull request says about the run, and when the run happens around it | `docs/agents/pr-workflow.md` |

Read the runbook before you write the first case. It holds the rules; what follows is only the shape of a run.

## Drive mode: the human's words pick the tools

The human's prompt decides whether a run may touch the screen; nothing else does.

- **Default — assume the human is at the machine.** Only drives that steal nothing run: a webview or browser drive, sockets, files, CLIs, and `screencapture -l` by window id. No pointer, no keyboard, no focus steal, no full screen, no permission prompts.
- **The human hands the machine over** — "I'm not using the machine", "you have full control", "screen is yours", or they ask for a check only the pointer can do. The pointer paths open: the macos-app.md driver, full screen, native menus, grant prompts. Check `HIDIdleTime` before each burst anyway, and the hand-over lasts for that run alone.
- **The human comes back** — input activity resets the idle clock mid-burst: stop the pointer work at once, fall back to the default, and name what was left undriven.

## The shape of a run

1. **Cases first.** Derive them from the docs, the code you changed and the E2E suite — including one case per neighbour feature. Verify every claim; a stale doc or a bot's answer is a lead, not truth.
2. **Run every case by hand.** Before-and-after for anything that changes state. No simulation, no reasoning about what should happen.
3. **Write it back to `docs/`.** The case table, the evidence, the gotchas, the findings, and the state you left behind.

## What blocks a hand-off

- A case you did not run. Report it unconfirmed; never as a pass.
- A neighbour feature you did not drive. Name it as uncovered.
- A failing case. Show the output and say it failed.
- No write-back. The change is not done until the evidence is in `docs/`.
- A dev server, watcher or container you started and left running. Kill it and check the port is free.
