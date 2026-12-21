---
name: polish
description: >-
  Run a live polish session: a fast run of small changes of any kind — a screen, a command's output, an API
  answer, a script, copy — where the user rules one change per turn, you make it, and they check it in the running
  target; on "that's it", the finish to done. Load it on "/polish TARGET", "start TARGET for development, I tell,
  you change, I validate", and on "that's it, review and finish the works" closing such a session. Not for a
  one-off look check (`ui-check`) or work built with no user in the loop.
argument-hint: "<target>"
---

# Polish

A polish session is a loop, while the user rules changes from the running target, then a finish, once they say they are done. The loop is built for speed: one small change per turn, nothing else run. `ui-check` owns the look and motion rules, `test-design` the cases, `manual-test` the run, the work board the item and `.claude/parts/done-gate/docs/definition-of-done.md` what done takes; this file puts them in order for this job.

## Start

1. Add one board item for the session, in the `epic` block of the target's topic, and move it in progress.
2. Start only the target, in its dev mode with hot reload where it has one, as a background task; the project's agent file names the command. Note the PID listening on its port: `lsof -ti tcp:<port> -sTCP:LISTEN`. A target with no process to keep running, such as a script or a command line tool, starts nothing: the user runs it.
3. Start the ledger, `rulings.md` in the item folder: a row per ruling, `| Ruling | Change | Lands in | Departure |`.

## The loop: one ruling per turn

- **Read the ruling from what the user sends, and say what you read in one line.** A screenshot: name the element. Pasted output or a log: name the line. A screen recording with a time range: write its frames into a folder of their own in the item folder, `<frames dir>`, an absolute path, and shrink them for reading, then read them in order:

  ```bash
  mkdir -p <frames dir>
  swift .claude/parts/testing/skills/manual-test/scripts/macos/image-tool.swift frames <movie> <from s> <to s> 0.1 <frames dir>
  sips -Z 1600 <frames dir>/*.png
  ```

- **Say where the fix lands before the edit**: the target, or the shared package on "shared" or when the fault is the package's. A "shared" ruling changes the package's own default, so every user of it gets it. A fix for one target takes an option the package has, or one you add there, never a value patched at the call site (for a screen, `ui-check`'s composition rule). A package change follows the package's own agent file.
- **Size the ruling before the edit** by `.claude/parts/done-gate/docs/work-size.md`. Build it in this session when it is `S`, or a small `M` on files no running peer holds: one new option or prop on a shared piece and its use, a few lines in each file. A larger `M` or an `L` goes to a peer: add it to the board as its own item, hand its build to a peer session, and keep taking the rulings you build here on files the peer does not hold. Its item reaches done by its own Definition of Done, not by this session's finish.
- **Make the smallest change and hand it back for the user to check.** The loop runs no test suite, no gate and no subagent, unless the user asks: the finish runs them once. Say when a change needs a restart that hot reload does not give.
- **A ruling that comes back "still not working" is reproduced before the next edit.** Run the case yourself and read what differs from the ask. A screen goes headless in Chromium and in WebKit (a Tauri app's page by `manual-test`'s `references/tauri-app.md`, a transition by `ui-check`'s frames), since a fix seen in one engine proves nothing in the other.
- **Fill the ledger row in the same turn**: the ruling in the user's words, what changed, target or package, and any place the build departs from the ask with its reason. A departure is also said in that turn's reply.

## The finish, on "that's it"

In this order:

1. **Size the work** by `.claude/parts/done-gate/docs/work-size.md` from the whole diff, and set it on the item.
2. **Review the whole diff against the ledger yourself**: every ruling met, none undone by a later one, no stray file.
3. **Tests**, chosen with `test-design`. Rewrite each test the change broke against the new behaviour. Add a case for each behaviour the loop fixed or added that a test can see, and see it fail on the old code by undoing the fix for one run. A look-only ruling gets no unit test: the `ui-check` pass proves it.
4. **The gates**: the target's checks and tests, the package's whole suite when it changed, and the tests of every other user of a package piece you changed.
5. **The docs**: the target's spec for each behaviour that changed, the package's doc for each piece that changed, and each ruling in the project's decision log where it keeps one. A question nobody ruled goes to its open questions.
6. **The manual run**, by `manual-test`, with the `ui-check` pass for a screen, its evidence in the item's `evidence/` and the ledger linked from the run record.
7. **The independent checks, whatever the size**: a `reviewer` gets the diff, the specs and the ledger; a `tester` gets the target and the cases. Start the reviewer and the tester in one message and edit nothing until each has reported. Each finding becomes a board defect, fixed with a case that fails first, and the fixes go back to the same agent by `SendMessage`.
8. **Close**: the defects to done with their evidence; commit by the workspace's commit rule; stop each process you started by its PID, and check its port is free. The item goes to done with `--prover` and `--reviewer` named, except where the workspace ends the change at a pull request: there it goes `in review` with the PR, and the workspace's pull request flow runs before done, since the work counts as done at the merge ([GitHub](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)). After the merge, the board's landing of merged pull requests moves an `S` item to done, and an `M` or `L` item moves to done with the prover and reviewer of step 7.
9. **Report** what changed, by surface; each defect fixed; every departure in the ledger; and what no check covered.
