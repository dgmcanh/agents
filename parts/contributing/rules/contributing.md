# Contributing a change: what must be true before it is handed in

How a change is handed in is the workspace's own contributing part's. Before it leaves your hands:

- **It has been tested by hand.** If it has not, load the `manual-test` skill and follow it end to end; it owns what "tested" means and which paths a run covers.
- **Its evidence and repro steps are kept**, where the `manual-test` skill's Phase 3 puts them.
- **Every sentence it writes about the code matches the final diff**: a README, a doc comment, a docs page, any text that goes with the change. Each one says what the code does at the head you hand in, no more: a claim the code holds only in part is scoped to that part, and a stale line goes.
- **Its cases pass.** If a case fails or could not be run, fix it or say so — never hand it in and hope.
