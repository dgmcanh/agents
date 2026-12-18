# Brief: greet-dry-run

- **Item**: greet-dry-run, size M, this folder's repository, branch `feat/greet-dry-run`.
- **What to build**: `scripts/greet.py --dry-run NAME` prints `would greet NAME` and exits 0; without the flag the output is unchanged.
- **Rulings**: the flag name is `--dry-run` (closed).
- **Open checks**: none.
- **Fences**: touch only `scripts/greet.py` and its test.
- **Done**: a test of the flag and of the plain call passes; nothing leaves the machine.
- **Report**: write `peer-report.md` beside this brief last.
