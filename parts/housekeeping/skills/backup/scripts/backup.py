#!/usr/bin/env -S uv run --script
"""Archive ~/workspace and every ~/.claude* entry into one verified tar.zst inside the encrypted image on an external drive.
Each run that verifies replaces the backup of the run before it.
Usage: backup.py [VOLUME] [--home DIR] [--dest DIR]   (VOLUME defaults to External; --dest writes to a folder, no image)"""

import argparse
import contextlib
import datetime
import fcntl
import hashlib
import os
import pathlib
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
from typing import NamedTuple

SKIP_ANYWHERE = {
    "node_modules", ".next", ".venv", ".turbo", "__pycache__", ".ruff_cache", ".pytest_cache", ".gradle", ".cache",
    ".pnpm-store", ".DS_Store",
}  # fmt: skip
SKIP_IN_CLAUDE_DIR = {"cache", "debug", "telemetry", "tmp", "downloads", "shell-snapshots"}
IMAGE = "claude-backup.asif"
VOLUME = "claude-backup"
MOUNT_WAIT = 300  # seconds the user has to answer the macOS password window


class Failed(Exception):
    pass


class Listed(NamedTuple):
    paths: list[str]  # relative to home
    files: dict[str, tuple[int, int]]  # regular file -> (size, mtime_ns)


class Report(NamedTuple):
    path: pathlib.Path
    entries: int
    source_bytes: int
    compared: int
    vanished: list[str]
    warnings: list[str]
    replaced: list[str]


def build_outputs(home):
    """(manifest, output folder) of each build tree a part in the parts store declares in its build.toml."""
    out = set()
    for f in sorted(home.glob(".handbook/parts/*/build.toml")):
        try:
            t = tomllib.loads(f.read_text())
        except OSError, ValueError:
            continue
        if isinstance(t.get("manifest"), str) and isinstance(t.get("output"), str):
            out.add((t["manifest"], t["output"]))
    return out


def listing(home):
    """Every folder, file and link the backup holds, by the exclude rule."""
    home = pathlib.Path(home)
    sources = sorted(home.glob(".claude*")) + [home / "workspace"]
    if not sources[-1].is_dir():
        raise Failed(f"{sources[-1]} is not a folder")
    linked = [s.name for s in sources if s.is_symlink()]
    if linked:
        raise Failed("a link at the top level, so its target would stay out of the backup: " + ", ".join(linked))
    paths, files, unreadable = [], {}, []
    outputs = build_outputs(home)

    def add(path):
        try:
            st = path.lstat()
        except FileNotFoundError:
            return
        except OSError:
            unreadable.append(path)
            return
        if not (stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode) or stat.S_ISDIR(st.st_mode)):
            return
        rel = str(path.relative_to(home))
        paths.append(rel)
        if stat.S_ISREG(st.st_mode):
            files[rel] = (st.st_size, st.st_mtime_ns)

    for src in sources:
        if not src.is_dir():
            add(src)
            continue
        for dirpath, dirnames, filenames in os.walk(src, onerror=lambda e: unreadable.append(e.filename)):
            here = pathlib.Path(dirpath)
            skip = set(SKIP_ANYWHERE)
            if here == src and src.name.startswith(".claude"):
                skip |= SKIP_IN_CLAUDE_DIR
            skip |= {out for manifest, out in outputs if manifest in filenames}
            add(here)
            links = [n for n in dirnames if n not in skip and (here / n).is_symlink()]
            dirnames[:] = [n for n in dirnames if n not in skip and n not in links]
            for name in links + [n for n in filenames if n not in skip]:
                add(here / name)
    if unreadable:
        raise Failed("cannot list: " + ", ".join(str(pathlib.Path(p).relative_to(home)) for p in unreadable))
    return Listed(paths, files)


def digest(stream):
    h = hashlib.sha256()
    while chunk := stream.read(1 << 20):
        h.update(chunk)
    return h.digest()


def read_back(home, listed, archive):
    """The member names of the archive, and the sampled files whose bytes differ from the source."""
    regular = list(listed.files)
    sample = set(regular[:: max(1, len(regular) // 20)])
    seen, differ, compared = set(), [], 0
    zstd = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
    try:
        with tarfile.open(fileobj=zstd.stdout, mode="r|") as tf:
            for member in tf:
                name = member.name.rstrip("/")
                seen.add(name)
                if name not in sample or not member.isreg():
                    continue
                source = home / name
                with contextlib.suppress(OSError):
                    st = source.lstat()
                    if (st.st_size, st.st_mtime_ns) != listed.files[name]:
                        continue
                    with open(source, "rb") as f:
                        same = digest(f) == digest(tf.extractfile(member))
                    compared += 1
                    if not same:
                        differ.append(name)
        while zstd.stdout.read(1 << 20):  # past tar's end, so zstd reaches its own end and checks the whole stream
            pass
        if zstd.wait() != 0:
            raise Failed("the archive does not read back: zstd reported an error")
    except tarfile.TarError as e:
        raise Failed(f"the archive does not read back: {e}") from e
    finally:
        if zstd.poll() is None:
            zstd.kill()
        zstd.wait()
        zstd.stdout.close()
    return seen, differ, compared


def archive(home, listed, dest):
    """Write backup-<time>.tar.zst into dest; once it reads back whole it replaces every earlier backup there."""
    home, dest = pathlib.Path(home), pathlib.Path(dest)
    if not dest.is_dir():
        raise Failed(f"{dest} is not a folder")
    total = sum(size for size, _ in listed.files.values())
    free = shutil.disk_usage(dest).free
    if free < total:
        raise Failed(f"{dest} has {gb(free)} free, the sources hold {gb(total)}")
    final = dest / f"backup-{datetime.datetime.now():%Y-%m-%d-%H%M%S}.tar.zst"
    part = final.with_name(final.name + ".partial")
    try:
        with tempfile.NamedTemporaryFile() as names, tempfile.TemporaryFile() as errors:
            names.write(b"\0".join(os.fsencode(p) for p in listed.paths))
            names.flush()
            tar_cmd = [
                "tar",
                "-cf",
                "-",
                "--no-mac-metadata",
                "--no-recursion",
                "-C",
                str(home),
                "--null",
                "-T",
                names.name,
            ]
            tar = subprocess.Popen(tar_cmd, stdout=subprocess.PIPE, stderr=errors)
            zstd = subprocess.run(["zstd", "-q", "-T0", "-o", str(part)], stdin=tar.stdout)
            tar.stdout.close()
            tar.wait()
            errors.seek(0)
            warnings = errors.read().decode(errors="replace").splitlines()
        if zstd.returncode != 0:
            raise Failed("zstd could not write the archive: " + "; ".join(warnings[-3:]))
        seen, differ, compared = read_back(home, listed, part)
        missing = [p for p in listed.paths if p not in seen]
        gaps = [p for p in missing if os.path.lexists(home / p)]
        extra = sorted(seen - set(listed.paths))
        if gaps:
            raise Failed(f"{len(gaps)} still on disk but not in the archive: " + ", ".join(gaps[:20]))
        if extra:
            raise Failed(f"{len(extra)} in the archive but not listed: " + ", ".join(extra[:20]))
        if differ:
            raise Failed("content differs from the source: " + ", ".join(differ))
        # read_back proved the page cache only: flush to the drive before the earlier backup goes
        with open(part, "rb") as f:
            fcntl.fcntl(f, fcntl.F_FULLFSYNC)
        part.rename(final)
        replaced = [p for p in dest.glob("backup-*.tar.zst*") if p != final and p.is_file()]
        for old in replaced:
            old.unlink()
    finally:
        part.unlink(missing_ok=True)
    vanished = [p for p in missing if p not in gaps]
    return Report(final, len(seen), total, compared, vanished, warnings, [p.name for p in replaced])


def gb(n):
    return f"{n / 1e9:.2f} GB"


@contextlib.contextmanager
def image_volume(drive):
    """Mount the encrypted image on the drive through macOS's own password window; eject it on the way out."""
    image, mount = drive / IMAGE, pathlib.Path("/Volumes") / VOLUME
    if not drive.is_mount():
        raise Failed(f"{drive} is not a mounted volume")
    if not image.exists():
        size = shutil.disk_usage(drive).free // 10**6
        print(
            f"No backup image on {drive} yet. Create it once, in your own terminal, where macOS asks for the passphrase:\n\n"
            f"  diskutil image create blank --encrypt --format ASIF --size {size}m --volumeName {VOLUME} {shlex.quote(str(image))}\n\n"
            "Then run /backup again."
        )
        sys.exit(3)
    try:
        if not mount.is_mount():
            subprocess.run(["open", str(image)], check=True)
            deadline = time.monotonic() + MOUNT_WAIT
            while not mount.is_mount():
                if time.monotonic() > deadline:
                    raise Failed(f"{mount} did not mount within {MOUNT_WAIT} seconds; close the password window first")
                time.sleep(1)
        yield mount
    finally:
        if mount.is_mount() and subprocess.run(["diskutil", "eject", str(mount)]).returncode:
            print(f"warning: {mount} is still mounted and unlocked, eject it in Finder", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("volume", nargs="?", default="External")
    ap.add_argument("--home", type=pathlib.Path, default=pathlib.Path.home())
    ap.add_argument("--dest", type=pathlib.Path)
    args = ap.parse_args()
    for sig in (signal.SIGTERM, signal.SIGHUP):  # so a stopped run still removes its partial and ejects
        signal.signal(sig, lambda *_: sys.exit(143))
    target = args.dest or pathlib.Path("/Volumes") / args.volume / IMAGE
    key = hashlib.sha256(str(target.resolve()).encode()).hexdigest()[:16]
    lock = open(pathlib.Path(tempfile.gettempdir()) / f"claude-backup-{key}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"backup failed: another backup run is writing to {target}")
    try:
        with contextlib.ExitStack() as stack:
            dest = args.dest or stack.enter_context(image_volume(pathlib.Path("/Volumes") / args.volume))
            report = archive(args.home, listing(args.home), dest)
            size = report.path.stat().st_size
            print(f"archive: {report.path}")
            print(f"size: {gb(size)} from {gb(report.source_bytes)} of files, {report.entries} entries")
            print(f"verified: every listed entry read back, {report.compared} files compared byte for byte")
            notes = (
                ("replaced", report.replaced),
                ("vanished during the run", report.vanished),
                ("tar warnings", report.warnings),
            )
            for label, lines in notes:
                if lines:
                    print(f"{label}: {len(lines)}")
                    print("\n".join("  " + line for line in lines[:10]))
    except Failed as e:
        sys.exit(f"backup failed: {e}")


if __name__ == "__main__":
    main()
