"""Long comment blocks a branch is answerable for, split from ones it merely touched.

Usage: find-added-long-comments.py <worktree> <base-ref>
A block is yours if you added it, or if after your edit no line of the original survives.
Matched by text rather than line number, so a block that only moved counts as neither.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.path.append(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "hook-kit", "hooks"))
from _common import is_comment, is_script_metadata  # noqa: E402

LIMIT = 2
worktree, base = sys.argv[1], sys.argv[2]


def run(args):
    return subprocess.run(args, cwd=worktree, capture_output=True, text=True).stdout


def blocks(lines, path):
    found, run_lines, start, in_block = [], [], 0, False
    for i, raw in enumerate(lines, 1):
        line = raw.strip()
        commented, in_block = is_comment(line, in_block, path)
        if commented:
            if not run_lines:
                start = i
            run_lines.append(line)
        else:
            if len(run_lines) > LIMIT and not is_script_metadata(run_lines):
                found.append((start, i - 1, "\n".join(run_lines)))
            run_lines = []
    if len(run_lines) > LIMIT and not is_script_metadata(run_lines):
        found.append((start, len(lines), "\n".join(run_lines)))
    return found


owned, touched = [], []
changed = [f for f in run(["git", "diff", "--name-only", f"{base}...HEAD"]).splitlines() if f.strip()]
for path in changed:
    if not path.endswith((".ts", ".tsx", ".mjs", ".js", ".py")):
        continue
    branch_text = run(["git", "show", f"HEAD:{path}"])
    base_text = run(["git", "show", f"{base}:{path}"])
    base_blocks = [text for _, _, text in blocks(base_text.splitlines(), path)]
    # A delimiter is not content: every block opens with `/**`, so counting it as a
    # survivor would make every rewritten block read as merely touched.
    trivial = {"/**", "*/", "*", "//", "/*"}
    base_lines = {line for text in base_blocks for line in text.splitlines() if line not in trivial}
    for start, end, text in blocks(branch_text.splitlines(), path):
        if text in base_blocks:
            continue
        # Yours only where no line of any original block survives in it.
        survivors = [line for line in text.splitlines() if line in base_lines]
        where = f"{path}:{start}-{end}  {len(text.splitlines())} lines"
        head = "    " + text.splitlines()[0][:110]
        if survivors:
            touched.append((where, head, len(survivors)))
        else:
            owned.append((where, head))

if owned:
    print("YOURS — added, or rewritten with no original line left:")
    for where, head in owned:
        print(where)
        print(head)
if touched:
    print("\nTOUCHED — original lines survive, so the cap is not inherited:")
    for where, head, survivors in touched:
        print(f"{where}  ({survivors} line(s) from the original still there)")
        print(head)

print(f"\n{worktree}: {len(owned)} yours, {len(touched)} touched, over {len(changed)} changed file(s)")
