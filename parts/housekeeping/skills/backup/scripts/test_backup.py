#!/usr/bin/env -S uv run --script
"""Drive backup.py on a fixture home in a temp folder; prints ok or FAIL per check, exits 1 on any FAIL.
Usage: test_backup.py"""

import hashlib
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import backup  # noqa: E402

FAILS = 0
SKIPPED_ANYWHERE = {
    "node_modules", ".next", ".venv", ".turbo", "__pycache__", ".ruff_cache", ".pytest_cache", ".gradle", ".cache",
    ".pnpm-store", ".DS_Store",
}  # fmt: skip
SKIPPED_IN_CLAUDE_DIR = ("cache", "debug", "telemetry", "tmp", "downloads", "shell-snapshots")


def check(name, ok, detail=""):
    global FAILS
    FAILS += not ok
    print(("ok   " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))


def put(path, text="x", mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if mode is not None:
        path.chmod(mode)


def run(home, dest, **env):
    return subprocess.run(
        [sys.executable, str(HERE / "backup.py"), "--home", str(home), "--dest", str(dest)],
        capture_output=True,
        text=True,
        env=os.environ | env,
    )


FAKE_TAR = """#!{python}
import os, subprocess, sys, time
mode, args = os.environ["FAKE_TAR"], sys.argv[1:]
if os.path.basename(sys.argv[0]) == "zstd":
    if mode == "hang-read" and "-dc" in args:
        open(os.environ["MARK"], "w").close()
        time.sleep(8)
    os.execv("{zstd}", ["zstd", *args])
if mode == "recurse":
    args.remove("--no-recursion")
rc = subprocess.run(["{tar}", *args]).returncode
if mode == "tamper":
    path = os.environ["TAMPER"]
    st = os.stat(path)
    open(path, "wb").write(b"#" * st.st_size)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
if mode == "hang":
    time.sleep(20)
sys.exit(rc)
"""


def faulty_tar(tmp):
    """A PATH whose tar and zstd misbehave as $FAKE_TAR says: recurse, tamper with $TAMPER, hang, or hang-read."""
    script = FAKE_TAR.format(python=sys.executable, tar=shutil.which("tar"), zstd=shutil.which("zstd"))
    for tool in ("tar", "zstd"):
        put(tmp / "bin" / tool, script, 0o755)
    return f"{tmp / 'bin'}:{os.environ['PATH']}"


def read(archive):
    """name -> (kind, mode, link target, sha256 of the content) for every member."""
    zstd = subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE)
    out = {}
    with tarfile.open(fileobj=zstd.stdout, mode="r|") as tf:
        for m in tf:
            body = tf.extractfile(m).read() if m.isfile() else b""
            kind = "dir" if m.isdir() else "link" if m.issym() else "file"
            out[m.name.rstrip("/")] = (kind, m.mode & 0o777, m.linkname, hashlib.sha256(body).hexdigest())
    zstd.wait()
    return out


def archives(dest):
    return sorted(dest.glob("backup-*.tar.zst"))


def fixture(home):
    ws, cl = home / "workspace", home / ".claude"
    put(ws / "proj/src/main.py", "print('hi')\n")
    put(ws / "proj/run.sh", "#!/bin/sh\n", 0o755)
    put(ws / "proj/.env", "TOKEN=fixture\n", 0o600)
    (ws / "proj/empty").mkdir()
    put(ws / "proj/a file with spaces.txt")
    put(ws / "proj/tên-tệp.txt")
    put(ws / "proj/line\nbreak.txt")
    put(ws / "proj/.git/HEAD", "ref: refs/heads/main\n")
    for name in SKIPPED_ANYWHERE - {".DS_Store"}:
        put(ws / "proj" / name / "inside.txt")
        put(ws / "proj/deep/deeper" / name / "inside.txt")
    put(ws / "proj/.DS_Store")
    put(ws / "proj/deep/.DS_Store")
    for name in ("build", "out", "dist", "coverage"):
        put(ws / "proj" / name / "kept.txt")
    put(home / ".handbook/parts/sample/build.toml", 'manifest = "Tally.toml"\noutput = "target"\n')
    put(home / ".handbook/parts/odd/build.toml", 'manifest = ["Tally.toml"]\noutput = "target"\n')
    put(ws / "tally/Tally.toml")
    put(ws / "tally/target/debug/big.o")
    put(ws / "notally/target/kept.txt")
    put(cl / "settings.json", "{}")
    put(cl / "projects/p/memory/MEMORY.md", "- note\n")
    for name in SKIPPED_IN_CLAUDE_DIR:
        put(cl / name / "inside.txt")
        put(home / ".claude-other" / name / "inside.txt")
        put(cl / "skills" / name / "kept.txt")
        put(ws / name / "kept.txt")
    put(home / ".claude-other/own.json", "{}")
    put(home / ".claude.json", '{"k": 1}')
    put(home / "elsewhere/not-a-source.txt")
    os.symlink("main.py", ws / "proj/src/link-to-file")
    os.symlink("../.claude/projects", ws / "link-to-dir")
    os.symlink("/nowhere/at/all", ws / "dangling")
    os.symlink(cl / "settings.json", home / ".claude-other/settings.json")
    os.mkfifo(ws / "proj/a-fifo")
    subprocess.run(["xattr", "-w", "com.example.note", "hello", str(ws / "proj/src/main.py")], check=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp).resolve()
        os.environ["TMPDIR"] = str(tmp)  # the script's lock files land here and go with the folder
        home, dest = tmp / "home", tmp / "dest"
        home.mkdir()
        dest.mkdir()
        fixture(home)

        r = run(home, dest)
        got = archives(dest)
        check(
            "a run over a readable tree succeeds and leaves one archive", r.returncode == 0 and len(got) == 1, r.stderr
        )
        if len(got) != 1:
            return
        m = read(got[0])
        check("no partial file is left beside the archive", not list(dest.glob("*.partial")))

        check(
            "a source file is archived with its content",
            m.get("workspace/proj/src/main.py", ("",) * 4)[3] == hashlib.sha256(b"print('hi')\n").hexdigest(),
        )
        check("an executable keeps mode 755", m.get("workspace/proj/run.sh", (0, 0))[1] == 0o755)
        check("a secret file is archived and keeps mode 600", m.get("workspace/proj/.env", (0, 0))[1] == 0o600)
        check("an empty folder is archived", m.get("workspace/proj/empty", ("",))[0] == "dir")
        check("git history is archived", "workspace/proj/.git/HEAD" in m)
        for name in ("a file with spaces.txt", "tên-tệp.txt", "line\nbreak.txt"):
            check(f"a file named {name!r} is archived", f"workspace/proj/{name}" in m)

        hit = sorted(n for n in m if set(n.split("/")) & SKIPPED_ANYWHERE)
        check("no build or dependency folder is archived at any depth, nor a .DS_Store", not hit, str(hit[:3]))
        for name in ("build", "out", "dist", "coverage"):
            check(f"a folder named {name} is kept", f"workspace/proj/{name}/kept.txt" in m)
        check(
            "a build output beside the manifest a part declares is left out",
            not [n for n in m if n.startswith("workspace/tally/target")],
        )
        check("the manifest itself is archived", "workspace/tally/Tally.toml" in m)
        check("a build output with no manifest beside it is kept", "workspace/notally/target/kept.txt" in m)

        for name in SKIPPED_IN_CLAUDE_DIR:
            check(
                f"{name} directly under a Claude config folder is left out",
                not [n for n in m if n.startswith((f".claude/{name}", f".claude-other/{name}"))],
            )
            check(
                f"{name} deeper in a config folder and in the workspace is kept",
                f".claude/skills/{name}/kept.txt" in m and f"workspace/{name}/kept.txt" in m,
            )
        check(
            "settings, memory and the sign-in file are archived",
            {".claude/settings.json", ".claude/projects/p/memory/MEMORY.md", ".claude.json", ".claude-other/own.json"}
            <= set(m),
        )
        check("a folder outside the sources is not archived", not [n for n in m if n.startswith("elsewhere")])

        check(
            "a link to a file is stored as a link",
            m.get("workspace/proj/src/link-to-file", ("", 0, ""))[::2] == ("link", "main.py"),
        )
        check(
            "a link to a folder is stored as a link and not followed",
            m.get("workspace/link-to-dir", ("", 0, ""))[::2] == ("link", "../.claude/projects")
            and not [n for n in m if n.startswith("workspace/link-to-dir/")],
        )
        check("a dangling link is stored", m.get("workspace/dangling", ("", 0, ""))[::2] == ("link", "/nowhere/at/all"))
        check(
            "a link between config folders is stored as a link",
            m.get(".claude-other/settings.json", ("",))[0] == "link",
        )
        check("a FIFO is skipped", "workspace/proj/a-fifo" not in m)
        check(
            "no AppleDouble member is written for a file with an extended attribute",
            not [n for n in m if n.rsplit("/", 1)[-1].startswith("._")],
        )

        before = got[0].read_bytes()
        put(home / "workspace/proj/added-later.txt")
        put(dest / "backup-2020-01-01-000000.tar.zst", "an older archive")
        put(dest / "backup-2020-01-02-000000.tar.zst.partial", "left by a killed run")
        put(dest / "notes.txt", "not a backup")
        (dest / "backup-folder.tar.zst.d").mkdir()
        r = run(home, dest)
        left = sorted(p.name for p in dest.iterdir())
        check(
            "the next run leaves its own archive as the only backup and keeps other files",
            r.returncode == 0
            and len(left) == 3
            and left[1:] == ["backup-folder.tar.zst.d", "notes.txt"]
            and len(archives(dest)) == 1
            and "workspace/proj/added-later.txt" in read(archives(dest)[0]),
            str(left) + r.stderr[-300:],
        )
        before = archives(dest)[0].read_bytes()

        # A file that still exists but cannot be read is a gap: the run fails and leaves no archive.
        dest2 = tmp / "dest2"
        dest2.mkdir()
        locked = home / "workspace/proj/locked.txt"
        put(locked, "secret", 0o000)
        r = run(home, dest2)
        check(
            "an unreadable file fails the run and is named",
            r.returncode != 0 and "workspace/proj/locked.txt" in r.stderr,
            r.stderr,
        )
        check(
            "a failed run leaves no archive and no partial file", not list(dest2.iterdir()), str(list(dest2.iterdir()))
        )
        r = run(home, dest)
        check(
            "a failed run leaves the earlier backup in place",
            r.returncode != 0
            and len(archives(dest)) == 1
            and archives(dest)[0].read_bytes() == before
            and not list(dest.glob("*.partial")),
            str(sorted(p.name for p in dest.iterdir())),
        )
        locked.unlink()

        sealed = home / "workspace/proj/sealed"
        put(sealed / "f.txt")
        sealed.chmod(0o000)
        r = run(home, dest2)
        check(
            "an unreadable folder fails the run and is named",
            r.returncode != 0 and "workspace/proj/sealed" in r.stderr,
            r.stderr,
        )
        sealed.chmod(0o755)

        sealed.chmod(0o644)
        r = run(home, dest2)
        check(
            "a folder that lists but cannot be entered fails the run and is named",
            r.returncode != 0 and "workspace/proj/sealed" in r.stderr and "Traceback" not in r.stderr,
            r.stderr,
        )
        sealed.chmod(0o755)

        path = faulty_tar(tmp)
        r = run(home, dest2, PATH=path, FAKE_TAR="recurse")
        check(
            "an archive holding entries the listing left out is not kept",
            r.returncode != 0 and "in the archive but not listed" in r.stderr and not list(dest2.iterdir()),
            r.stderr,
        )
        r = run(home, dest2, PATH=path, FAKE_TAR="tamper", TAMPER=str(home / ".claude/settings.json"))
        check(
            "an archive whose sampled file differs from the disk is not kept",
            r.returncode != 0 and ".claude/settings.json" in r.stderr and not list(dest2.iterdir()),
            r.stderr,
        )

        (home / "workspace/proj/big.bin").write_bytes(os.urandom(8 << 20))
        cmd = [sys.executable, str(HERE / "backup.py"), "--home", str(home), "--dest", str(dest2)]
        proc = subprocess.Popen(cmd, env=os.environ | {"PATH": path, "FAKE_TAR": "hang"}, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 15
        while not list(dest2.glob("*.partial")) and time.monotonic() < deadline:
            time.sleep(0.05)
        started = bool(list(dest2.glob("*.partial")))
        r = run(home, dest2)
        check(
            "a run is refused while another run writes to the same place",
            started and r.returncode != 0 and "another backup run" in r.stderr and len(list(dest2.iterdir())) == 1,
            r.stderr,
        )
        proc.send_signal(signal.SIGTERM)
        code = proc.wait(timeout=15)
        check(
            "a run stopped midway removes its partial file",
            started and code == 143 and not list(dest2.iterdir()),
            f"started={started} exit={code} left={[p.name for p in dest2.iterdir()]}",
        )

        mark = tmp / "reading-back"
        env = os.environ | {"PATH": path, "FAKE_TAR": "hang-read", "MARK": str(mark)}
        proc = subprocess.Popen(cmd, env=env, stderr=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 15
        while not mark.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        proc.send_signal(signal.SIGTERM)
        err = proc.communicate(timeout=20)[1]
        check(
            "a run stopped during the read-back exits as stopped, reports no failed archive and removes its partial",
            mark.exists() and proc.returncode == 143 and "backup failed" not in err and not list(dest2.iterdir()),
            f"exit={proc.returncode} stderr={err[-200:]}",
        )

        # A file deleted between the listing and the archiving is reported, and the run still passes.
        dest3 = tmp / "dest3"
        dest3.mkdir()
        listed = backup.listing(home)
        (home / "workspace/proj/src/main.py").unlink()
        report = backup.archive(home, listed, dest3)
        check(
            "a file that vanished after the listing is reported and the archive is kept",
            report.vanished == ["workspace/proj/src/main.py"] and len(archives(dest3)) == 1,
            str(report),
        )

        dest4 = tmp / "dest4"
        dest4.mkdir()
        (home / "workspace").rename(home / "gone")
        r = run(home, dest4)
        check(
            "a home with no workspace folder fails the run and says so",
            r.returncode != 0 and "workspace is not a folder" in r.stderr and not list(dest4.iterdir()),
            r.stderr,
        )
        (home / "gone").rename(home / "workspace")

        os.symlink(home / "elsewhere", home / ".claude-linked")
        r = run(home, dest4)
        check(
            "a config folder that is itself a link fails the run and is named",
            r.returncode != 0 and ".claude-linked" in r.stderr and not list(dest4.iterdir()),
            r.stderr,
        )
        (home / ".claude-linked").unlink()

        r = run(home, tmp / "no-such-dest")
        check("a destination that does not exist fails the run", r.returncode != 0, r.stderr)

    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
