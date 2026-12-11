---
name: ui-polish
description: >-
  Run a live polish session on an app's UI: the user rules one change per turn from a screenshot, a story or a
  screen recording, you make it in the app or, on "shared", in the component library, and they check it in the
  running window; on "that's it", the finish to done. Load it on "/ui-polish APP", "start the APP window for
  development, I tell, you change, I validate", and on "that's it, review and finish the works" closing such a
  session. Not for a one-off look check (`ui-check`) or a new screen built with no user in the loop.
argument-hint: "<app>"
---

# UI polish

A polish session is a loop, while the user rules changes from the running app, then a finish, once they say they are done. `ui-check` owns the look and motion rules, `test-design` the cases, `manual-test` the run, `board` the item and `.claude/parts/done-gate/docs/definition-of-done.md` what done takes; this file puts them in order for this job.

## Start

1. Add one board item for the session, in the `epic` block of the app's topic, and move it in progress.
2. Start the app's dev mode, and the component library's Storybook when the project has one, each as a background task; the project's agent file names the commands. Note the PID listening on each port: `lsof -ti tcp:<port> -sTCP:LISTEN`.
3. Start the ledger, `rulings.md` in the item folder: a row per ruling, `| Ruling | Change | Lands in | Departure |`.

## The loop: one ruling per turn

- **Read the ruling from what the user sends, and say what you read in one line.** A screenshot: name the element. A story: open it on the Storybook port. A screen recording with a time range: write its frames into a folder of their own in the item folder, `<frames dir>`, an absolute path, and shrink them for reading, then read them in order:

  ```bash
  mkdir -p <frames dir>
  swift .claude/parts/testing/skills/manual-test/scripts/macos/image-tool.swift frames <movie> <from s> <to s> 0.1 <frames dir>
  sips -Z 1600 <frames dir>/*.png
  ```

- **Say where the fix lands before the edit**: the app, or the component library on "shared" or when the fault is the library's. A "shared" ruling changes the library's own default, so every app that uses the component gets it. A fix for one app takes a variant or a prop the library has, or one you add there, never a value at the call site (`ui-check`'s composition rule). A library change follows the library's own agent file.
- **Make the smallest change and hand it back for the user to check in the running window.** The loop runs no test suite and no gate, unless the user asks: the finish runs them once. Say when a change needs a restart that hot reload does not give.
- **A ruling that comes back "still not working" is measured before the next edit.** Drive the page headless in Chromium and in WebKit (a Tauri app's page by `manual-test`'s `references/tauri-app.md`, a transition by `ui-check`'s frames) and read what differs. Storybook in Chrome and a Tauri app's WebKit differ in transitions and in when a frame paints, so a fix seen in one engine proves nothing in the other.
- **Fill the ledger row in the same turn**: the ruling in the user's words, what changed, app or library, and any place the build departs from the ask with its reason. A departure is also said in that turn's reply.

## The finish, on "that's it"

In this order:

1. **Size the work** by `.claude/parts/done-gate/docs/work-size.md` from the whole diff, and set it on the item.
2. **Review the whole diff against the ledger yourself**: every ruling met, none undone by a later one, no stray file.
3. **Tests**, chosen with `test-design`. Rewrite each test the new UI broke against the new behaviour. Add a case for each behaviour the loop fixed or added that a test can see, and see it fail on the old code by undoing the fix for one run. A look-only ruling gets no unit test: the `ui-check` pass proves it.
4. **The gates**: the app's checks and tests, the library's whole suite when it changed, its browser tests included, and the tests of every other app that uses a library component you changed.
5. **The docs**: the app's spec for each screen that changed, the library's doc for each component that changed, and each ruling in the project's decision log where it keeps one. A question nobody ruled goes to its open questions.
6. **The manual run**, by `manual-test` with the `ui-check` pass, its evidence in the item's `evidence/` and the ledger linked from the run record.
7. **The independent checks, whatever the size**: a `reviewer` gets the diff, the specs and the ledger; a `tester` gets the pages and the matrix. Start the reviewer and the tester in one message and edit nothing until each has reported. Each finding becomes a board defect, fixed with a case that fails first, and the fixes go back to the same agent by `SendMessage`.
8. **Close**: the defects and the item to done with their evidence, `--prover` and `--reviewer` named; commit by the workspace's commit rule; stop each process you started by its PID, and check its port is free.
9. **Report** what changed, by surface; each defect fixed; every departure in the ledger; and what no check covered.
