"""Apply one wrong value per run to a throwaway copy of a repo and show whether the test meant to catch it turns red.

uv run mutate.py <repo> <mutations.json> <test command...>
mutations.json: [{"file": "<path in repo>", "old": "<text found once>", "new": "<wrong text>", "expect": "<words of the failing test's name>"}]
A Rust repo is passed at its Cargo workspace root, the folder that holds `target/`: the copies build into one clone of it.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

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


def left_out(folder: str, names: list[str]) -> set[str]:
    # a cargo target/ holds CACHEDIR.TAG or sits beside a Cargo.toml; the copy builds into its own seeded one instead
    here = Path(folder)
    cargo = {
        n for n in names if n == "target" and ((here / n / "CACHEDIR.TAG").exists() or (here / "Cargo.toml").exists())
    }
    return cargo | {n for n in names if n in ("node_modules", ".git")}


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
    for entry in source.iterdir():
        if entry.is_symlink():
            relink(entry, place / entry.name, root, copy, ignore)
        elif entry.is_dir() and (entry.name.startswith("@") or entry.name == ".bin"):
            mirror(entry, place / entry.name, root, copy, ignore)
        elif entry.is_dir() and entry.name.startswith("."):
            # a package store such as bun's .bun: a dev server serves only files under the copy, so it is cloned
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
    # a cargo copy takes fresh file times, so cargo rebuilds what the last mutation built into the shared target
    cargo = (source / "Cargo.toml").exists()
    ignore = left_out if cargo else shutil.ignore_patterns("node_modules", ".git")
    shutil.copytree(
        source,
        copy,
        ignore=ignore,
        symlinks=True,
        copy_function=shutil.copy if cargo else shutil.copy2,
    )
    link_modules(source, copy, ignore)


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    source, mutations, command = Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text()), sys.argv[3:]
    missed = 0
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / source.name
        env = dict(os.environ)
        if (source / "Cargo.toml").exists():
            # one target for the copies alone, never the tree's own; an APFS clone of it keeps the registry crates built
            env["CARGO_TARGET_DIR"] = str(Path(tmp) / ".cargo-target")
            seed = (source / "target").resolve()
            if seed.is_dir() and subprocess.run(["cp", "-c", "-R", seed, env["CARGO_TARGET_DIR"]]).returncode:
                shutil.rmtree(env["CARGO_TARGET_DIR"], ignore_errors=True)
        fresh_copy(source, copy)
        base = subprocess.run(command, cwd=copy, capture_output=True, text=True, env=env)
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
            run = subprocess.run(command, cwd=copy, capture_output=True, text=True, env=env)
            failed = failed_lines(run.stdout + run.stderr)
            bites = run.returncode != 0 and any(m["expect"] in line for line in failed)
            missed += not bites
            print(
                f"{'BITES' if bites else 'MISSED'} exit={run.returncode} {m['file']}: {m['old'].strip()[:60]!r} -> {m['new'].strip()[:40]!r}"
            )
            for line in failed[:4]:
                print(f"    {line[:150]}")
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
