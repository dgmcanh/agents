# Shared agent rules

The rules every workspace under `~/workspace` applies, and that name no workspace. A `SessionStart` hook in each workspace's `.claude/settings.json` `cat`s this file into every session — a `CLAUDE.md` `@` import cannot reach `../agents/`, and `README.md` here says why and how `wire.sh` wires it. Paths are plain code, not links, because the file is read from more than one workspace.

## Where a new rule goes

**Test it once, before you write it.** Does the rule name a repository, a service, a tracker, a project key, a local env, a board, a vendor, or a language stack that belongs to one workspace only?

- **No** — it goes in `../agents/`: a standing rule in this file, a doc runbook under `../agents/docs/`, a shared skill under `../agents/skills/`, a reference file under that skill's own `references/`. Every wired workspace loads it the moment it lands.
- **Yes** — it goes in that workspace's own `CLAUDE.md`, `.claude/` or `docs/`.

**Never copy a rule into more than one file.** One owner, one wording. A workspace file that bends a shared rule states only the bend and names the rule it bends. The same test decides a skill and a reference doc, not just a prose rule.

## Standing rules

Apply every rule below in every session.

- **Check `./docs` for related docs** at the start of a session or a piece of work, and whenever you need context. **After you finish a piece of work, write what you learned back to `./docs`** — gotchas, solved problems, business logic.
- **Plan non-trivial changes in plan mode.** When `EnterPlanMode` is available and a change edits or creates several files, research first (read the relevant files), then present the plan with `EnterPlanMode` and keep answering questions until the user approves it.
- **When uncertain, run it — for any action** (coding, investigation, PR review, debugging, doc-writing). When a claim is ambiguous or the code alone cannot confirm it, reproduce it before you write it down or act on it — run the code path, hit the endpoint, query the DB. Report or commit only what you confirmed; what you could not verify, say so and mark it unconfirmed rather than dropping or overstating it.
- **Verify by set difference against the source of truth, never by looking for the names you expect.** Searching for the items you have in mind only confirms what you already thought of. Take the full set from the thing that defines it — every file in the tree, every path the code declares, every row the table holds — and diff it against what actually happened. Example: "do these test files run in CI" is answered by diffing every test file in the tree at that commit against the files the job log shows.
- **Read the target files and their siblings before you change one**, and match the surrounding code: its naming, its idiom, its own formatter config. Report the change by `path:line`, with what you ran, what passed, what failed with its shortest decisive line, and what you did not cover.
- **Ask whether the code is needed before you write it.** Check what already exists — a helper, an installed dependency, a platform or database feature — and reuse it. New code is the last option, and what you write stays reusable and maintainable.
- **No workarounds — solve it the way the library offers, or change the library.** Read the documentation, the types and the release notes, and use the official API for the job. Never step around a blocked path: no patching a library's internals, no undocumented flag, no private field, no copy of a vendored file, no second host name or fake value to dodge a check, no `sleep` in place of a real wait, no retry loop around a call you are using wrongly, no `any` to silence a type. When the official path stays blocked, stop, name the limit and where the vendor states it, and bring the user a library, framework or service that supports the case, with what it costs. If a shortcut is the only way through, it is the user's call: show it, name what it gives up, and wait. Mark an approved shortcut in the code with a short comment naming the limit. A workaround you find in existing code is a finding: report it, do not copy it.
- **Write the test first**, then load the **`manual-test` skill** before you hand any code change back. A manual run of the change AND of the features it could break is mandatory before you report done, commit, or open a pull request. The skill owns every rule behind that sentence.
- **Reply in labelled lines, never prose blocks.** Open with the answer in one line — the verdict, the state, or the correction; if you got something wrong, say so in that first line. Then one bold label per thing that matters (`**Why:**`, `**Still true:**`, `**Tested:**`, `**Blocked:**`), each at most 2 lines. Close with what you need from the user, numbered, one line each. No headers, no tables, no restating the question, no closing recap. A finding carries its `path:line` and the shortest decisive evidence; anything longer lives in the doc and the reply points at it. Asked for detail, give it in full.
- **Tear down what you started.** Any dev server, watcher or infra you spin up for testing (a `pnpm dev`, a standalone service, a Vite preview, a one-off `docker compose up`) is killed when your testing is done, unless the user says to keep it. Verify the ports are free before you report done.
- **A generated asset belongs in the workspace, not in the scratchpad.** A screenshot, a rendered PDF, an export, a diagram, a captured log, a sample payload — anything someone may look at again — is written into the workspace tree before you report done, and the reply cites that path. The scratchpad disappears with the session. Which folder owns which evidence is the workspace's own rule.
- **Never take the user's screen.** Any check that needs a real browser goes through the `manual-test` skill (`references/browser.md`): headless by default, and a headed run that never activates.
- **Around a PR, `docs/agents/pr-workflow.md` owns it** — how many PRs, what happens before one opens, and the description.
- **Brief a subagent narrowly — it starts with nothing** and re-pays this file and any skill it loads.
  - **A subagent writing code is told to read `../agents/rules.md` first.** No `SessionStart` hook reaches one, so the conventions arrive only where the brief names the file.
  - **Do not spawn one for what you already verified.** Spawn one when the claim carries weight and you did not confirm it.
  - **Put the material in the prompt** — the doc text, the diff, the claim list, the error. Never make an agent search for what you already hold.
  - **Name the exact files** with `path:line`, and tell it not to read outside them. A brief with no paths becomes a workspace-wide grep.
  - **One agent, many claims.** One call per claim pays the whole preamble per claim.
  - **Match the model to the job.** `model: "sonnet"` or `"haiku"` for a mechanical check — does this symbol exist, does this command still run. Default model for judgment.
  - **Smallest tool set.** A read-only check goes to `Explore`, or to a `general-purpose` agent given `Read` and `Grep` only.
  - **Its last message is its whole report** — nobody sees the files it wrote or the commands it ran. It never ends a turn on a tool call, it reports what blocked it, and since `AskUserQuestion` hands it nothing back, it reports the question instead of waiting.

## Writing a rule for agents

This governs the rule files themselves: this file, a workspace `CLAUDE.md`, `docs/agents/doc-rules.md`, a `SKILL.md`. Every rule below comes from a failure these files already had.

- **One owner per rule.** Write the rule only in its owner and give every other file a pointer or nothing. The owners: this file for what holds in every workspace; the workspace `CLAUDE.md` for that workspace's defaults, env and tracker; the `manual-test` skill for how a change is tested; `docs/agents/pr-workflow.md` for the work around opening your own PR; `doc-rules.md` for what goes in a doc and how it reads; a `SKILL.md` for the job it is named after, and for routing only where another file owns the job.
- **Say it once inside the owner too.** A rule stated many ways in one section is noise to a model — the mechanics get lost in the repetition. One statement, one test, one grep pattern.
- **Config beats prose, and a gate beats a warning.** A rule a tool can enforce goes in `.claude/settings.json` (a `deny` rule, a hook). `settings.json` stays per workspace and is never shared. Prose is for what config cannot express. For a hook:
  - **Put a content rule on `PreToolUse`.** A `PostToolUse` hook fires after the write has landed, so the model may reason past it.
  - **A hook that only refuses is half a channel.** Have it also state the rule once per session from `hookSpecificOutput.additionalContext` on a passing call (`Read` in the matcher gets it in before the first write). `systemMessage` goes to the user, not the model.
  - **A hook on `tool_input.file_path` sees `Edit`, `MultiEdit` and `Write`, not `Bash`.** Pair it with a `PostToolUse` Bash check over the files the command touched (`hooks/_common.py` has the helper), and gate text that leaves the machine on the outbound tool itself, before it is sent.
  - **The gated rules live in `hooks/`**: the comment cap, the counting ban (markdown, code comments, Jira, Confluence, Slack, `gh` bodies) and `git-guard.py` (commit message shape, skipping hooks, merging, force pushes). A gated rule keeps its one line of prose, so an agent writes it right the first time.
  - **Fail open on the hook's own errors.** One that exits non-zero on a malformed payload wedges every session in the workspace.
- **Put it where it is read, at the size it is read.** This file and every `CLAUDE.md` load on every turn of every session, so a rule there must be worth that. A rule only a docs job needs belongs in `doc-rules.md`; a rule only one job needs belongs in that job's skill.
- **Gate a skill to the jobs that need it.** A skill whose description matches every task loads on every task. If its own routing table would answer "nothing here applies to you", the trigger is too wide.
- **Name the compliant form.** A rule, or a hook, that refuses without saying the shape that passes makes people guess — the comment cap once never said a doc block counted, so people shortened their prose, which could not help.
- **A rule file obeys the rules it states.** Agents copy the style of the file they read.
- **Budget.** This file and each `CLAUDE.md` stay under roughly 150 lines. Adding a rule means checking whether an older one is now dead.

## Cross-cutting conventions

- **Code comments: an absolute minimum, capped at 2 lines, delimiters included.** A JSDoc or TSDoc block counts, on an exported type too, and one very long line counts as a paragraph. A compliant block is a single `/** like this */` line, or 2 `//` lines; a `/**` on its own line with prose under it is already over. A comment earns its place on a hard block, an edge case or a gotcha — never to restate the code, never on every function. The usual shapes: one short line over a function saying what it answers (`// state labels, off the flow definition`), one short line on a prop whose name does not say enough (`label // in English`). No comment inside an argument object, an options literal or a call's params — hoist the value to a named variable or drop the comment. No tool or plugin name as a prefix (no `ponytail:`). A comment-heavy file is not a licence: match its naming and idiom, never its comment density, and leave its comments alone.
- **A paragraph-long comment is a code smell.** If the code needs a paragraph to explain why it works or why a workaround is there, fix the code. Reasoning that needs a paragraph goes in the doc or the pull request.
- **Merging a pull request is the user's, never an agent's.** No agent merges, squashes, rebase-merges or auto-merges a pull request, in any repository, however green the checks. Agents push, open, answer review threads and report the state; a person presses merge. Do not ask for it either — report that it is ready. The same holds for anything a merge sets off, a package publish above all.
- **Commits**: Conventional Commits (`feat:`, `fix:`, `chore:`, etc.). The message carries the summary only, no details.
- **Secrets**: never commit secrets or credentials.

## Git and version control

- **A branch that exists on the remote is append-only.** Every later change is a new commit on top. No `commit --amend`, no `rebase`, no squash, no `reset` that drops a pushed commit, no `push --force` or `--force-with-lease`. Fix a bad commit with a follow-up commit or `git revert`. Before the first push, an amend or a local rebase is fine.
- **"Sync", "update from main" and "rebase onto main" all mean a merge commit on a pushed branch.** Run `git merge origin/main` (or `git pull --no-rebase`) and resolve conflicts in the merge commit. Read "rebase" as the user's word for "get main's changes", never as permission to replay commits — ask first if a real rebase looks unavoidable.
  - **A branch never pushed may rebase onto `main`/`master`.** Check before you pick: `git log origin/<branch>` failing, or no upstream in `git status -sb`, means it was never pushed.
- **A chain updates link by link, each parent merged into its child.** With `main <- a <- b`: merge `main` into `a`, push `a`, then merge `a` into `b`. Never merge `main` straight into `b` — that duplicates main's changes in the diff and makes `a`'s pull request unreadable.
- **The one exception is the stacked-PR flow**, where `gh stack` rebases and force-pushes by design; `docs/agents/pr-workflow.md` owns it.
- **Verify in a throwaway copy, never in place — and `cp -R` does not make one from a worktree.** In a linked worktree `.git` is a file pointing at `<main repo>/.git/worktrees/<name>`, so a `cp -R` copy writes every git command to the original's index. The failure is silent: a check in the copy looks right while the damage lands in a tree you are not watching. Take a second checkout with `git worktree add`, or copy only the files you need into a directory with no `.git`.
  - **After any experiment, run `git status` first.** `git diff HEAD` empty with `git diff --cached` non-empty means only the index is wrong: repair it with a mixed `git reset HEAD`. Never `--hard` on that diagnosis.
- **Clean up the temporary branches and worktrees you made** — a scratch branch, a review branch, a `git worktree` for a PR. Remove worktrees with `git worktree remove` and report what you removed. Only what you created in this session: the shared long-lived checkouts and the user's branches are not yours.
  - **Never delete uncommitted work.** Check the branch and the worktree first (`git status`, and commits the branch has that its base does not). If any exist, stop and ask the user whether to commit them to a feature branch or park them in a `git stash`.
