"""Drives mutate.py over a synthetic repo: a mutation its test catches, one no test reads, one whose text is not in the file."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
# a parts store whose one part declares a build tree, as the rust part's build.toml does
STORE = Path(tempfile.mkdtemp())
(STORE / ".handbook/parts/sample").mkdir(parents=True)
(STORE / ".handbook/parts/sample/build.toml").write_text(
    'manifest = "Tally.toml"\noutput = "target"\noutput_env = "TALLY_TARGET_DIR"\nchecks = []\n'
)
(STORE / ".handbook/parts/checks-only").mkdir()
(STORE / ".handbook/parts/checks-only/build.toml").write_text("checks = ['x']\n")
os.environ["HOME"] = str(STORE)
CHECK = 'grep -q "^2$" value.txt || { echo "✗ value is two"; exit 1; }; echo "✔ value is two"'


def run(repo: Path, mutations: list[dict], check: str = CHECK) -> subprocess.CompletedProcess:
    spec = repo.parent / "mutations.json"
    spec.write_text(json.dumps(mutations))
    return subprocess.run(
        [sys.executable, HERE / "mutate.py", repo, spec, "sh", "-c", check], capture_output=True, text=True
    )


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp) / "repo"
    repo.mkdir()
    (repo / "value.txt").write_text("2\n")
    (repo / "notes.txt").write_text("unread\n")
    bite = {"file": "value.txt", "old": "2", "new": "3", "expect": "value is two"}
    out = run(
        repo,
        [
            bite,
            {"file": "notes.txt", "old": "unread", "new": "changed", "expect": "value is two"},
            {"file": "value.txt", "old": "9", "new": "3", "expect": "x"},
        ],
    )
    lines = out.stdout.splitlines()
    assert lines[0].startswith("BITES exit=1 value.txt"), lines
    assert lines[1] == "    ✗ value is two", lines
    assert lines[2].startswith("MISSED exit=0 notes.txt"), lines
    assert lines[3].startswith("SKIPPED value.txt: '9' found 0 times"), lines
    assert out.returncode == 1, out.returncode
    assert (repo / "value.txt").read_text() == "2\n", "the source repo was edited"
    assert run(repo, [bite]).returncode == 0
    # an expect that names a renamed test, while the mutation turns another test red, reads apart from a gap
    other = run(repo, [{**bite, "expect": "value equals two"}])
    assert other.stdout.startswith("OTHER exit=1 value.txt"), other.stdout
    assert "    ✗ value is two" in other.stdout.splitlines(), other.stdout
    assert other.returncode == 1, other.returncode
    crash = subprocess.run(
        [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
        + ['grep -q "^2$" value.txt || { echo "running"; echo "boom in setup" >&2; exit 3; }'],
        capture_output=True,
        text=True,
    )
    assert crash.stdout.startswith("OTHER exit=3 value.txt"), crash.stdout
    assert "    no failed test named, last line: boom in setup" in crash.stdout.splitlines(), crash.stdout
    # a mutation that hangs the tests, in a process the test command starts, is stopped and counted as caught,
    # after the tests' own cleanup ran
    started, scratch = time.monotonic(), Path(tmp) / "test-scratch"
    hang = subprocess.run(
        [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
        + [f'grep -q "^2$" value.txt || {{ mkdir {scratch}; trap "rm -r {scratch}; exit 1" TERM; sleep 600 & wait; }}'],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert time.monotonic() - started < 30, time.monotonic() - started
    assert hang.stdout.startswith("TIMEOUT value.txt"), hang.stdout
    assert hang.returncode == 0, hang.returncode
    assert not scratch.exists(), "the tests' own cleanup did not run"
    pid_file = Path(tmp) / "sleep.pid"

    def left_running(what: str) -> None:
        for sleeper in map(int, pid_file.read_text().split()):
            try:
                os.kill(sleeper, signal.SIGKILL)
                raise AssertionError(f"{what} left the test's sleep {sleeper} running")
            except ProcessLookupError:
                pass

    # tests that ignore the polite stop are killed all the same, a helper that no longer holds their output or sits in
    # its own process group included
    for deaf in (
        f'trap "" TERM; sleep 600 & echo $! > {pid_file}; wait',
        f"(trap '' TERM; exec sleep 600) >/dev/null 2>&1 & echo $! > {pid_file}; sleep 600",
        f"set -m; sleep 600 & echo $! > {pid_file}; set +m; wait",
        f"trap : TERM; while true; do sleep 600 & echo $! >> {pid_file}; wait; done",
    ):
        pid_file.unlink(missing_ok=True)
        cut = subprocess.run(
            [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
            + [f'grep -q "^2$" value.txt || {{ {deaf}; }}'],
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert cut.stdout.startswith("TIMEOUT value.txt"), cut.stdout
        left_running(f"a timeout of `{deaf}`")
    # a process that left the tree before the stop, still holding the output, does not keep mutate.py waiting
    orphan = subprocess.run(
        [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
        + [f'grep -q "^2$" value.txt || {{ (sleep 600 & echo $! > {pid_file}); sleep 600; }}'],
        capture_output=True,
        text=True,
        timeout=60,
    )
    os.kill(int(pid_file.read_text()), signal.SIGKILL)
    assert orphan.stdout.startswith("TIMEOUT value.txt"), orphan.stdout
    # a red run is read by its own exit, though a process it left behind still holds the output
    left = subprocess.run(
        [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
        + [f'grep -q "^2$" value.txt || {{ (sleep 600 & echo $! > {pid_file}); echo "✗ another test"; exit 1; }}'],
        capture_output=True,
        text=True,
        timeout=60,
    )
    os.kill(int(pid_file.read_text()), signal.SIGKILL)
    assert left.stdout.startswith("OTHER exit=1 value.txt"), left.stdout
    assert left.returncode == 1, left.returncode
    # a task runner's result cache does not shorten the baseline, so a slow suite that misses reads as MISSED
    for cache in (".turbo/cache", "node_modules/.cache/turbo"):
        (repo / cache).mkdir(parents=True)
        (repo / cache / "2").write_text("")
        cached = subprocess.run(
            [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
            + [f"[ -f {cache}/$(cat value.txt) ] || sleep 6"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        shutil.rmtree(repo / cache.split("/")[0])
        assert cached.stdout.startswith("MISSED exit=0 value.txt"), (cache, cached.stdout)
    # another tool's state under node_modules/.cache, such as a downloaded server binary, reaches the copy
    (repo / "node_modules" / ".cache" / "mongodb-binaries").mkdir(parents=True)
    (repo / "node_modules" / ".cache" / "mongodb-binaries" / "mongod").write_text("")
    (repo / "node_modules" / ".cache" / ".eslintcache").write_text("")
    (repo / "node_modules" / ".cache" / "@babel" / "register").mkdir(parents=True)
    (repo / "node_modules" / ".cache" / "@babel" / "register" / "cache.json").write_text("")
    # and the runs' writes there stay in the copy
    caches = ["mongodb-binaries/mongod", ".eslintcache", "@babel/register/cache.json"]
    cache_write = "".join(f"echo run >> node_modules/.cache/{c}; " for c in caches)
    kept = run(repo, [bite], "[ -f node_modules/.cache/mongodb-binaries/mongod ] || exit 1; " + cache_write + CHECK)
    written = "".join((repo / "node_modules" / ".cache" / c).read_text() for c in caches)
    shutil.rmtree(repo / "node_modules")
    assert kept.stdout.startswith("BITES exit=1 value.txt"), kept.stdout
    assert written == "", f"the runs wrote into the source's node_modules/.cache: {written!r}"
    # an unreadable node_modules/.cache is linked with a note, not a crash
    (repo / "node_modules" / ".cache").mkdir(parents=True)
    (repo / "node_modules" / ".cache").chmod(0)
    sealed = run(repo, [bite])
    (repo / "node_modules" / ".cache").chmod(0o755)
    shutil.rmtree(repo / "node_modules")
    assert sealed.stdout.startswith("BITES exit=1 value.txt"), (sealed.stdout, sealed.stderr[-300:])
    assert "node_modules/.cache links to the source" in sealed.stderr, sealed.stderr
    # Nx's committed wrapper reaches the copy; only its caches stay behind
    (repo / ".nx" / "cache").mkdir(parents=True)
    (repo / ".nx" / "nxw.js").write_text("")
    nx = run(repo, [bite], "[ -f .nx/nxw.js ] && [ ! -e .nx/cache ] || exit 1; " + CHECK)
    shutil.rmtree(repo / ".nx")
    assert nx.stdout.startswith("BITES exit=1 value.txt"), nx.stdout
    # mutate.py stopped mid-hang from its terminal (Ctrl-C, Ctrl-\, a hangup, a kill of the job, or a second Ctrl-C
    # during the stop of tests that ignore the first) leaves no test process running
    stops = [("Ctrl-C", signal.SIGINT, ""), ("Ctrl-\\", signal.SIGQUIT, ""), ("hangup", signal.SIGHUP, "")]
    stops += [("kill", signal.SIGTERM, ""), ("second Ctrl-C", signal.SIGINT, 'trap "" INT TERM; ')]
    for stop, sig, deaf in stops:
        pid_file.unlink(missing_ok=True)
        hung = subprocess.Popen(
            [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
            + [f'grep -q "^2$" value.txt || {{ {deaf}echo $$ > {pid_file}; exec sleep 600; }}'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            # a killed mutate.py leaves its copy behind, so it goes in this check's own folder
            env={**os.environ, "TMPDIR": tmp},
        )
        deadline = time.monotonic() + 20
        while not pid_file.exists() or not pid_file.read_text().strip():
            assert hung.poll() is None and time.monotonic() < deadline, f"mutate.py ended first: {hung.poll()}"
            time.sleep(0.1)
        os.killpg(hung.pid, sig)
        if stop == "second Ctrl-C":
            time.sleep(1)
            os.killpg(hung.pid, sig)
        assert hung.wait(timeout=15) != 0, f"a {stop} let mutate.py finish as if nothing stopped it"
        time.sleep(0.5)
        left_running(f"a {stop}")
    (repo / "value.txt").write_text("5\n")
    red = run(repo, [{"file": "value.txt", "old": "5", "new": "6", "expect": "value is two"}])
    assert red.returncode == 1 and red.stdout.startswith("BASELINE RED exit=1"), red.stdout
    assert "BITES" not in red.stdout, red.stdout
    plain = [sys.executable, HERE / "mutate.py", repo, repo.parent / "mutations.json", "sh", "-c"]
    (repo / "value.txt").write_text("2\n")
    (repo.parent / "mutations.json").write_text(json.dumps([bite]))
    worded = subprocess.run(
        [*plain, 'grep -q "^2$" value.txt || { echo "FAIL value is two"; exit 1; }'], capture_output=True, text=True
    )
    assert worded.stdout.startswith("BITES exit=1 value.txt"), worded.stdout
    # a quiet Rust test run names a failed test only as `<name> --- FAILED`
    (repo.parent / "mutations.json").write_text(json.dumps([{**bite, "expect": "value_is_two"}]))
    quiet = subprocess.run(
        [*plain, 'grep -q "^2$" value.txt || { echo "value_is_two --- FAILED"; exit 101; }'],
        capture_output=True,
        text=True,
    )
    assert quiet.stdout.startswith("BITES exit=101 value.txt"), quiet.stdout
    # Python's unittest names a failed test as `FAIL: <name>`, and a test that raised as `ERROR: <name>`
    for word in ("FAIL", "ERROR"):
        caught = subprocess.run(
            [*plain, f'grep -q "^2$" value.txt || {{ echo "{word}: test_value_is_two (t.T)"; exit 1; }}'],
            capture_output=True,
            text=True,
        )
        assert caught.stdout.startswith("BITES exit=1 value.txt"), (word, caught.stdout)
    # a Rust test's own failure line, and a target/ the copy leaves behind but reaches through TALLY_TARGET_DIR
    (repo / "Tally.toml").write_text("[workspace]\n")
    for target in (repo / "target", repo / "crate" / "target"):
        target.mkdir(parents=True)
        (target / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55\n")
    tally = (
        '[ ! -e target ] && [ ! -e crate/target ] && [ -e "$TALLY_TARGET_DIR/CACHEDIR.TAG" ] '
        '|| { echo "FAIL target handling"; exit 1; }; '
        'touch "$TALLY_TARGET_DIR/built"; '
        'grep -q "^2$" value.txt || { echo "test config::tests::value_is_two ... FAILED"; exit 101; }'
    )
    (repo.parent / "mutations.json").write_text(json.dumps([{**bite, "expect": "value_is_two"}]))
    clean = {k: v for k, v in os.environ.items() if k != "TALLY_TARGET_DIR"}
    built = subprocess.run([*plain, tally], capture_output=True, text=True, env=clean)
    assert built.stdout.startswith("BITES exit=101 value.txt"), built.stdout
    assert "test config::tests::value_is_two ... FAILED" in built.stdout, built.stdout
    assert not (repo / "target" / "built").exists(), "a copy built into the source's own target"
    # a target/ that is a link to a folder elsewhere is cloned, never linked
    real = Path(tmp) / "real-target"
    shutil.move(repo / "target", real)
    (repo / "target").symlink_to(real)
    linked = subprocess.run(
        [*plain, '[ ! -L "$TALLY_TARGET_DIR" ] || { echo "FAIL linked target"; exit 1; }; ' + tally],
        capture_output=True,
        text=True,
        env=clean,
    )
    assert linked.stdout.startswith("BITES exit=101 value.txt"), linked.stdout
    assert not (real / "built").exists(), "a copy built into the linked target"
    (repo / "target").unlink()
    shutil.move(real, repo / "target")
    # a build tree whose target lives elsewhere still builds the copies into their own
    outside = Path(tmp) / "elsewhere"
    outside.mkdir()
    shutil.rmtree(repo / "target")
    shutil.rmtree(repo / "crate")
    (repo.parent / "mutations.json").write_text(json.dumps([bite]))
    away = subprocess.run(
        [*plain, f'[ "$TALLY_TARGET_DIR" != "{outside}" ] || {{ echo "FAIL shared target"; exit 1; }}; ' + CHECK],
        capture_output=True,
        text=True,
        env={**clean, "TALLY_TARGET_DIR": str(outside)},
    )
    assert away.stdout.startswith("BITES exit=1 value.txt"), away.stdout
    (repo / "Tally.toml").unlink()
    # a build tree's copy carries fresh file times, so its build never takes a restored file for one it already built
    (repo / "Tally.toml").write_text("[workspace]\n")
    os.utime(repo / "value.txt", (1000, 1000))
    (repo.parent / "mutations.json").write_text(json.dumps([bite]))
    fresh = subprocess.run(
        [*plain, '[ "$(stat -f %m value.txt)" -gt 100000 ] || { echo "FAIL stale time"; exit 1; }; ' + CHECK],
        capture_output=True,
        text=True,
    )
    assert fresh.stdout.startswith("BITES exit=1 value.txt"), fresh.stdout
    (repo / "Tally.toml").unlink()
    os.utime(repo / "notes.txt", (1000, 1000))
    kept = subprocess.run(
        [
            *plain,
            '[ "$(stat -f %m notes.txt)" -lt 100000 ] || { echo "FAIL time not kept"; exit 1; }; '
            f'[ "$TALLY_TARGET_DIR" = "{outside}" ] || {{ echo "FAIL env changed"; exit 1; }}; ' + CHECK,
        ],
        capture_output=True,
        text=True,
        env={**clean, "TALLY_TARGET_DIR": str(outside)},
    )
    assert kept.stdout.startswith("BITES exit=1 value.txt"), kept.stdout
    # a repo with no Tally.toml at its root keeps a nested target/ in its copy, as it always did
    (repo / "sub" / "target").mkdir(parents=True)
    (repo / "sub" / "target" / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55\n")
    nested = subprocess.run(
        [*plain, '[ -e sub/target/CACHEDIR.TAG ] || { echo "FAIL nested target"; exit 1; }; ' + CHECK],
        capture_output=True,
        text=True,
    )
    assert nested.stdout.startswith("BITES exit=1 value.txt"), nested.stdout
    # a target/ its build wrote no CACHEDIR.TAG into still stays out and seeds the copies; a package's own
    # node_modules, as bun keeps it, reaches the copy
    (repo / "Tally.toml").write_text("[workspace]\n")
    shutil.rmtree(repo / "sub")
    (repo / "target").mkdir()
    (repo / "target" / "seed").write_text("built\n")
    (repo / "pkg" / "node_modules" / "dep").mkdir(parents=True)
    # a link into a part the copy leaves out keeps reaching the source's
    (repo / ".git").mkdir(exist_ok=True)
    (repo / ".git" / "marker").write_text("git\n")
    (repo / "pkg" / "node_modules" / "wasm").symlink_to("../../target")
    (repo / "pkg" / "node_modules" / "hooks").symlink_to("../../.git")
    untagged = subprocess.run(
        [
            *plain,
            '[ ! -e target ] && [ -e "$TALLY_TARGET_DIR/seed" ] && [ -e pkg/node_modules/dep ] '
            "&& [ -e pkg/node_modules/wasm/seed ] && [ -e pkg/node_modules/hooks/marker ] "
            '|| { echo "FAIL untagged target or package modules"; exit 1; }; ' + CHECK,
        ],
        capture_output=True,
        text=True,
        env=clean,
    )
    assert untagged.stdout.startswith("BITES exit=1 value.txt"), untagged.stdout
    shutil.rmtree(repo / "target")
    shutil.rmtree(repo / "pkg")
    (repo / "Tally.toml").unlink()
    # a folder named target that is no build tree's output keeps its node_modules link
    (repo / "web" / "target" / "node_modules" / "dep").mkdir(parents=True)
    kept_target = subprocess.run(
        [*plain, '[ -e web/target/node_modules/dep ] || { echo "FAIL target modules"; exit 1; }; ' + CHECK],
        capture_output=True,
        text=True,
    )
    assert kept_target.stdout.startswith("BITES exit=1 value.txt"), kept_target.stdout
    shutil.rmtree(repo / "web")
    # a workspace package linked into another's node_modules by a relative link is the copy's, mutation and all
    (repo / "lib").mkdir()
    (repo / "lib" / "value.txt").write_text("2\n")
    (repo / "app" / "node_modules" / "@ws").mkdir(parents=True)
    (repo / "app" / "node_modules" / "@ws" / "lib").symlink_to("../../../lib")
    (repo.parent / "mutations.json").write_text(
        json.dumps([{"file": "lib/value.txt", "old": "2", "new": "3", "expect": "sibling is two"}])
    )
    # a command in .bin, a node_modules that is a link and a link out of the repo each reach the right file
    (repo / "app" / "node_modules" / ".bin").mkdir()
    # a package's own node_modules, as npm keeps a version it cannot hoist, stays inside the linked package
    (repo / "app" / "node_modules" / "foo" / "node_modules" / "bar").mkdir(parents=True)
    (repo / "app" / "node_modules" / ".bin" / "two").symlink_to("../@ws/lib/value.txt")
    (repo.parent / "outside").write_text("here\n")
    (repo / "app" / "node_modules" / "out").symlink_to(
        os.path.relpath(repo.parent / "outside", repo / "app" / "node_modules")
    )
    (repo / "store" / "@ws").mkdir(parents=True)
    (repo / "store" / "@ws" / "lib").symlink_to("../../lib")
    (repo / "tool").mkdir()
    (repo / "tool" / "node_modules").symlink_to("../store")
    # a package's node_modules that links to the root's reaches the copy's root node_modules
    (repo / "node_modules" / "@ws").mkdir(parents=True, exist_ok=True)
    (repo / "node_modules" / "@ws" / "lib").symlink_to("../../lib")
    (repo / "kit").mkdir()
    (repo / "kit" / "node_modules").symlink_to("../node_modules")
    reads = (
        "app/node_modules/@ws/lib/value.txt app/node_modules/.bin/two tool/node_modules/@ws/lib/value.txt"
        " kit/node_modules/@ws/lib/value.txt"
    )
    sibling = subprocess.run(
        [
            *plain,
            'grep -q here app/node_modules/out || { echo "FAIL link out of the repo"; exit 1; }; '
            f'for f in {reads}; do [ -e $f ] || {{ echo "FAIL missing $f"; exit 1; }}; done; '
            f'for f in {reads}; do grep -q "^2$" $f && exit 0; done; echo "✗ sibling is two"; exit 1',
        ],
        capture_output=True,
        text=True,
    )
    assert sibling.stdout.startswith("BITES exit=1 lib/value.txt"), sibling.stdout
    # a file reached through a link out of the copy is never mutated, so the source keeps it
    (repo.parent / "mutations.json").write_text(
        json.dumps([{"file": "app/node_modules/out", "old": "here", "new": "gone", "expect": "out"}])
    )
    out = subprocess.run([*plain, "true"], capture_output=True, text=True)
    assert out.stdout.startswith("SKIPPED app/node_modules/out"), out.stdout
    assert (repo.parent / "outside").read_text() == "here\n"
    for gone in ("lib", "app", "store", "tool", "kit"):
        shutil.rmtree(repo / gone)
    (repo / "node_modules" / "@ws" / "lib").unlink()
    # a package in bun's store reaches the copy's own file, since a dev server serves only files inside its root
    pkg = repo / "node_modules" / ".bun" / "w@1" / "node_modules" / "w"
    pkg.mkdir(parents=True)
    (pkg / "worker.js").write_text("w\n")
    (repo / "node_modules" / "w").symlink_to(".bun/w@1/node_modules/w")
    (repo / "ui" / "node_modules").mkdir(parents=True)
    (repo / "ui" / "node_modules" / "w").symlink_to("../../node_modules/.bun/w@1/node_modules/w")
    # a store link out of the repo, or into a part the copy leaves out, keeps reaching the source's
    (repo / ".git").mkdir(exist_ok=True)
    (repo / ".git" / "marker").write_text("git\n")
    (pkg.parent / "out").symlink_to(os.path.relpath(repo.parent / "outside", pkg.parent))
    (pkg.parent / "hooks").symlink_to(os.path.relpath(repo / ".git", pkg.parent))
    # an unreadable file in a store still leaves a run that reads
    (repo / "node_modules" / ".vite").mkdir()
    (repo / "node_modules" / ".vite" / "locked").write_text("x\n")
    (repo / "node_modules" / ".vite" / "a-ro").mkdir()
    (repo / "node_modules" / ".vite" / "a-ro" / "f").write_text("r\n")
    (repo / "node_modules" / ".vite" / "a-ro").chmod(0o555)
    (repo / "node_modules" / ".vite" / "zlocked").write_text("x\n")
    (repo / "node_modules" / ".vite" / "zlocked").chmod(0)
    (repo / "node_modules" / ".vite" / "locked").chmod(0)
    # a read-only folder in a store is cleared with the copy before the next mutation
    (pkg.parent / "ro").mkdir()
    (pkg.parent / "ro" / "f").write_text("r\n")
    (pkg.parent / "ro" / "out").symlink_to(os.path.relpath(repo.parent / "outside", pkg.parent / "ro"))
    (pkg.parent / "ro").chmod(0o555)
    (pkg.parent / "ro2").mkdir()
    (pkg.parent / "ro2" / "f").write_text("r\n")
    (pkg.parent / "ro2").chmod(0o555)
    (repo.parent / "mutations.json").write_text(json.dumps([bite]))
    store = subprocess.run(
        [
            *plain,
            "here=$(pwd -P); for f in node_modules/w/worker.js ui/node_modules/w/worker.js; do "
            'case $(realpath $f) in "$here"/*) ;; *) echo "FAIL store outside the copy: $f"; exit 1;; esac; done; '
            "grep -q here node_modules/.bun/w@1/node_modules/out "
            "&& grep -q here node_modules/.bun/w@1/node_modules/ro/out "
            "&& grep -q git node_modules/.bun/w@1/node_modules/hooks/marker "
            '|| { echo "FAIL store link out of the copy"; exit 1; }; ' + CHECK,
        ],
        capture_output=True,
        text=True,
    )
    assert store.stdout.startswith("BITES exit=1 value.txt"), store.stdout
    assert (pkg / "worker.js").read_text() == "w\n"
    assert "node_modules/.vite" in store.stderr, store.stderr
    (repo / "node_modules" / ".vite" / "locked").chmod(0o644)
    (repo / "node_modules" / ".vite" / "zlocked").chmod(0o644)
    (repo / "node_modules" / ".vite" / "a-ro").chmod(0o755)
    (pkg.parent / "ro").chmod(0o755)
    (pkg.parent / "ro2").chmod(0o755)
    shutil.rmtree(repo / "node_modules")
    shutil.rmtree(repo / "ui")
print("ok mutate")
