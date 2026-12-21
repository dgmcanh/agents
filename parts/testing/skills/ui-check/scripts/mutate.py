"""Apply one wrong value per run to a throwaway copy of a repo and show whether the test meant to catch it turns red.

uv run mutate.py <repo> <mutations.json> <test command...>
mutations.json: [{"file": "<path in repo>", "old": "<text found once>", "new": "<wrong text>", "expect": "<words of the failing test's name>"}]
A repo of a build tree a part declares in its build.toml is passed at the folder holding its manifest and output
folder: the copies build into one clone of that output.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path


def build_trees() -> list[dict]:
    """Each build tree a part in the parts store declares in its build.toml; one missing a key is skipped."""
    out = []
    for f in sorted((Path.home() / ".handbook/parts").glob("*/build.toml")):
        try:
            t = tomllib.loads(f.read_text())
        except OSError, ValueError:
            continue
        if all(isinstance(t.get(k), str) for k in ("manifest", "output", "output_env")):
            out.append(t)
    return out


TREES = build_trees()


def tree_at(folder: Path) -> dict | None:
    return next((t for t in TREES if (folder / t["manifest"]).exists()), None)


FAILED = ("✗", "✖", "not ok", "(fail)", "×", "FAIL ", "FAIL:", "ERROR:")


def failed_lines(out: str) -> list[str]:
    lines = [line.strip() for line in out.splitlines()]
    return [
        line
        for line in lines
        if line.startswith(FAILED)
        or (line[:1].isdigit() and ")" in line[:4])
        or (line.startswith("test ") and line.endswith(" ... FAILED"))
        or line.endswith(" --- FAILED")
    ]


def plain_left_out(folder: str, names: list[str]) -> set[str]:
    # Turbo's and Nx's result caches would replay the baseline in a second; Nx's committed .nx/nxw.js stays
    nx = Path(folder).name == ".nx"
    return {n for n in names if n in ("node_modules", ".git", ".turbo") or nx and n in ("cache", "workspace-data")}


def left_out(folder: str, names: list[str]) -> set[str]:
    # a build output holds CACHEDIR.TAG or sits beside its manifest; the copy builds into its own seeded one instead
    here = Path(folder)
    built = {
        n
        for t in TREES
        for n in names
        if n == t["output"] and ((here / n / "CACHEDIR.TAG").exists() or (here / t["manifest"]).exists())
    }
    return built | plain_left_out(folder, names)


def copied(root: Path, inside: Path, ignore) -> bool:
    # whether the copy holds this path of the repo; a node_modules counts, since the walk rebuilds it
    folder = root
    for part in inside.parts:
        if part != "node_modules" and part in ignore(str(folder), [part]):
            return False
        folder = folder / part
    return True


def relink(entry: Path, place: Path, root: Path, copy: Path, ignore) -> None:
    # a link into a part of the repo the copy holds, such as a workspace package, reaches the copy's file
    target = entry.resolve()
    inside = target.is_relative_to(root) and copied(root, target.relative_to(root), ignore)
    place.symlink_to(copy / target.relative_to(root) if inside else target)


def store(source: Path, place: Path, root: Path, copy: Path, ignore) -> None:
    # an APFS clone shares the blocks; its relative links reach the copy's own packages
    if subprocess.run(["cp", "-c", "-R", source, place], capture_output=True).returncode:
        shutil.rmtree(place, onexc=unlock)
        try:
            shutil.copytree(source, place, symlinks=True)
        except OSError as err:
            shutil.rmtree(place, onexc=unlock)
            place.symlink_to(source)
            print(f"note: {source} links to the source, as it could not be copied: {err}", file=sys.stderr)
            return
    for folder, dirs, files in os.walk(place):
        for name in dirs + files:
            link = Path(folder) / name
            if link.is_symlink() and not (link.exists() and link.resolve().is_relative_to(copy.resolve())):
                if not os.access(folder, os.W_OK):
                    os.chmod(folder, 0o700)
                link.unlink()
                relink(source / link.relative_to(place), link, root, copy, ignore)


def mirror(source: Path, place: Path, root: Path, copy: Path, ignore) -> None:
    place.mkdir()
    cache = source.name == ".cache"
    for entry in source.iterdir():
        walked = not cache and entry.is_dir() and (entry.name.startswith("@") or entry.name in (".bin", ".cache"))
        # an unreadable .cache cannot be walked, so it goes to store, which links it with a note
        walked = walked and (entry.name != ".cache" or os.access(entry, os.R_OK | os.X_OK))
        if entry.is_symlink():
            relink(entry, place / entry.name, root, copy, ignore)
        elif cache and entry.name in ("turbo", "nx"):
            # where Turbo 1 and Nx 16 keep their result caches, left out like plain_left_out's
            continue
        elif walked:
            mirror(entry, place / entry.name, root, copy, ignore)
        elif cache or entry.is_dir() and entry.name.startswith("."):
            # a package store such as bun's .bun, which a dev server serves only from under the copy, and a tool's
            # cache, which the runs write, are cloned
            store(entry, place / entry.name, root, copy, ignore)
        else:
            (place / entry.name).symlink_to(entry)


def link_modules(source: Path, copy: Path, ignore) -> None:
    # every node_modules the source holds, a package's own included, reaches the copy at its place
    for folder, dirs, _ in os.walk(source):
        if "node_modules" in dirs:
            modules = Path(folder) / "node_modules"
            place = copy / modules.relative_to(source)
            if modules.is_symlink():
                relink(modules, place, source, copy, ignore)
            else:
                mirror(modules, place, source, copy, ignore)
        # the walk goes only where the copy went
        dirs[:] = [d for d in dirs if d not in ignore(folder, dirs)]


def unlock(remove, path: str, err: BaseException) -> None:
    # a read-only folder a store brought along takes its entries' removal only once it is writable
    if isinstance(err, FileNotFoundError):
        return
    if remove not in (os.unlink, os.rmdir):
        raise err
    os.chmod(Path(path).parent, 0o700)
    remove(path)


def fresh_copy(source: Path, copy: Path) -> None:
    if copy.exists():
        shutil.rmtree(copy, onexc=unlock)
    # a build tree's copy takes fresh file times, so its build redoes what the last mutation built into the shared output
    tree = tree_at(source) is not None
    ignore = left_out if tree else plain_left_out
    shutil.copytree(
        source,
        copy,
        ignore=ignore,
        symlinks=True,
        copy_function=shutil.copy if tree else shutil.copy2,
    )
    link_modules(source, copy, ignore)


def tests(command: list[str], cwd: Path, env: dict, limit: float | None = None) -> subprocess.CompletedProcess | None:
    """The test command's result, or None once it runs past limit seconds."""
    # the output goes to files, so the run ends with the command, though a process it left behind still writes there
    with tempfile.TemporaryFile("w+", errors="replace") as out, tempfile.TemporaryFile("w+", errors="replace") as err:
        with subprocess.Popen(command, cwd=cwd, env=env, stdout=out, stderr=err) as run:
            try:
                run.wait(timeout=limit)
            except BaseException as stop:
                stop_tree(run)
                if not isinstance(stop, subprocess.TimeoutExpired):
                    raise
                return None
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(command, run.returncode, out.read(), err.read())


def stop_tree(run: subprocess.Popen) -> None:
    """Stops the test command and every process under it: SIGTERM so they clean up, SIGKILL to what is left after 5 s."""
    # a second Ctrl-C waits until the tree is gone, so it cannot skip the SIGKILL
    held = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
    try:
        live = [run.pid]
        for sig in (signal.SIGTERM, signal.SIGKILL):
            # read again before each signal: a parent that outlived the SIGTERM may have started new children
            live = under(live)
            for tick in range(50):
                run.poll()
                live = [pid for pid in live if signalled(pid, sig if tick == 0 else 0)]
                if not live:
                    break
                time.sleep(0.1)
        run.wait()
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, held)


def under(roots: list[int]) -> list[int]:
    """The processes given and every process under them, read from `ps`."""
    table = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True).stdout.split()
    children: dict[int, list[int]] = {}
    for pid, parent in zip(table[::2], table[1::2]):
        children.setdefault(int(parent), []).append(int(pid))
    tree, todo = [], list(roots)
    while todo:
        tree.append(todo.pop())
        todo += children.get(tree[-1], [])
    return tree


def signalled(pid: int, sig: int) -> bool:
    """Whether the process was there to take the signal; one of another user's is out of reach."""
    try:
        os.kill(pid, sig)
        return True
    except ProcessLookupError, PermissionError:
        return False


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    source, mutations, command = Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text()), sys.argv[3:]
    missed = 0
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / source.name
        env = dict(os.environ)
        if tree := tree_at(source):
            # one output for the copies alone, never the tree's own; an APFS clone of it keeps the dependencies built
            out = env[tree["output_env"]] = str(Path(tmp) / ".build-output")
            seed = (source / tree["output"]).resolve()
            if seed.is_dir() and subprocess.run(["cp", "-c", "-R", seed, out]).returncode:
                shutil.rmtree(out, ignore_errors=True)
        fresh_copy(source, copy)
        started = time.monotonic()
        base = tests(command, copy, env)
        # StrykerJS's default limit: a mutation run past it hangs, which counts as caught
        limit = (time.monotonic() - started) * 1.5 + 5
        if base.returncode != 0:
            print(f"BASELINE RED exit={base.returncode}: the tests fail with no mutation, so no bite can be read")
            for line in failed_lines(base.stdout + base.stderr)[:4]:
                print(f"    {line[:150]}")
            return 1
        for m in mutations:
            fresh_copy(source, copy)
            path = copy / m["file"]
            # a file reached through a link to the source would be mutated in the source itself
            if not path.resolve().is_relative_to(copy.resolve()):
                print(f"SKIPPED {m['file']}: a link to outside the copy, so the source would change")
                missed += 1
                continue
            text = path.read_text()
            if text.count(m["old"]) != 1:
                print(f"SKIPPED {m['file']}: {m['old'].strip()[:60]!r} found {text.count(m['old'])} times")
                missed += 1
                continue
            path.write_text(text.replace(m["old"], m["new"]))
            run = tests(command, copy, env, limit)
            change = f"{m['file']}: {m['old'].strip()[:60]!r} -> {m['new'].strip()[:40]!r}"
            if run is None:
                print(f"TIMEOUT {change}, past {limit:.0f} s")
                continue
            failed = failed_lines(run.stdout + run.stderr)
            bites = run.returncode != 0 and any(m["expect"] in line for line in failed)
            missed += not bites
            # red, but not on the expected test: a renamed test or a wrong expect, never a gap
            word = "BITES" if bites else "OTHER" if run.returncode != 0 else "MISSED"
            print(f"{word} exit={run.returncode} {change}")
            # a red run with no test line crashed, or its runner names none: show where it stopped, on stderr first
            last = (run.stderr.strip() or run.stdout.strip() or "(none)").splitlines()[-1]
            tail = [f"no failed test named, last line: {last}"]
            for line in failed[:4] or (tail if run.returncode else []):
                print(f"    {line[:150]}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
