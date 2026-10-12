# Brief: PEER

## Who you are
You are `PEER`, a peer session started by `PARENT`. Send `PARENT` your result with `SendMessage`.

## Read first
`../agents/rules.md`, then the skill this job needs (`pr-review`, `manual-test`, …), then the topic's hand-over or plan files: PATHS.

## The job
The targets with their exact heads or paths, and what to check in each.

## Limits
Never post, push, `checkout` in a shared checkout, approve anything, print a secret, or run a process listing (`ps aux`, `pgrep -fl`). Add what this job must also never do.

## Report
Write `.workspace/board/TOPIC/runs/CREW/JOB-PEER.md` in this shape, then send `PARENT` one `SendMessage` line naming the file, then wait:

- **Result:** one line — the verdict or the state.
- **Files:** each file read, changed or written, by path.
- **Failures:** each one with its `path:line` and the shortest decisive evidence.
- **Unproved:** each claim or case not run or not confirmed, and what blocked it.
