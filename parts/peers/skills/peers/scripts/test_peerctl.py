# /// script
# requires-python = ">=3.14"
# ///
"""Drives peerctl against a fake claude on its own tmux server: the guards, the stop and start decisions, and the reads."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from pathlib import Path

P = os.environ.get("P") or str(Path(__file__).with_name("peerctl.py"))
SOCK = f"pc-test-{os.getpid()}"
FAKE = Path(tempfile.mkdtemp(prefix="test-peerctl-"))
FAKE_CLAUDE = """#!/bin/sh
# pc-slow draws its prompt after 2 s, pc-prompt asks a permission question, pc-crash exits 3, pc-hang ignores /exit
case " $* " in *" -p "*)
  read -r prompt; echo "args $* cfg=${CLAUDE_CONFIG_DIR:-unset}"; d='[]'; [ -n "$PC_PIDFILE" ] && echo $$ > "$PC_PIDFILE"
  e='{"tool_name":"Edit","tool_use_id":"t1","tool_input":{}}'
  case "$prompt" in *pc-slowrun*) sleep 30;; *pc-deny*) d="[$e,{\\"tool_name\\":\\"Bash\\",\\"tool_use_id\\":\\"t2\\",\\"tool_input\\":{\\"command\\":\\"rm x\\"}}]";; esac
  echo "[1]"
  echo "{\\"type\\":\\"result\\",\\"subtype\\":\\"success\\",\\"result\\":\\"first turn\\",\\"permission_denials\\":[$e]}"
  echo "{\\"type\\":\\"result\\",\\"subtype\\":\\"success\\",\\"is_error\\":false,\\"result\\":\\"got $prompt\\",\\"permission_denials\\":$d}"
  exit 0;; esac
case "$*" in *pc-slow*) sleep 2;; esac
echo "fake claude $* cfg=${CLAUDE_CONFIG_DIR:-unset} ❯"
case "$*" in *pc-crash*) exit 3;; *pc-prompt*) echo "Do you want to proceed?";; esac
while IFS= read -r l; do echo "$l"; [ "$l" = /exit ] && case "$*" in *pc-hang*) ;; *) exit 0;; esac; done
"""


def exe(path: Path, body: str) -> None:
    path.write_text(body)
    path.chmod(0o755)


def run(*args: str, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, P, *args], capture_output=True, text=True, timeout=180, env={**os.environ, **env}
    )


def out(*args: str, **env: str) -> str:
    r = run(*args, **env)
    return r.stdout + r.stderr


def start(name: str, *opts: str, **env: str) -> subprocess.CompletedProcess:
    r = run("start", name, "--cwd", str(FAKE), *opts, **env)
    time.sleep(1)
    return r


def listed() -> str:
    return out("list")


def setUpModule() -> None:
    exe(FAKE / "claude", FAKE_CLAUDE)
    exe(FAKE / "open", "#!/bin/sh\n")  # nothing opens a URI on the real machine
    for k in ("TERM_PROGRAM", "PEERCTL_TABS", "CLAUDE_LAUNCHER", "PEER_TABS_SOCK", "PEERCTL_PARENT", "PEERCTL_HOOK"):
        os.environ.pop(k, None)
    os.environ.pop("CLAUDE_ACCOUNTS", None)
    os.environ["PEERCTL_SOCKET"] = SOCK
    os.environ["PATH"] = f"{FAKE}:{os.environ['PATH']}"


def tearDownModule() -> None:
    subprocess.run(["tmux", "-L", SOCK, "kill-server"], capture_output=True)
    shutil.rmtree(FAKE, ignore_errors=True)


class Guards(unittest.TestCase):
    """A refused start exits non-zero and leaves no peer behind."""

    def refused(self, *args: str, **env: str) -> None:
        before = listed()
        r = run(*args, **env)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(listed(), before)

    def test_refuses_a_haiku_peer_unless_it_is_a_probe(self):
        self.refused("start", "pc-h", "--model", "Haiku")
        self.assertEqual(start("pc-h", "--model", "haiku", "--probe", "what status a session reads").returncode, 0)
        self.assertIn("pc-h", listed())

    def test_refuses_the_name_self_which_context_reads_as_this_session(self):
        self.refused("start", "self")

    def test_refuses_a_live_name_and_leaves_that_peer_running(self):
        start("pc-live")
        self.refused("start", "pc-live", "--cwd", str(FAKE))
        self.assertIn("pc-live alive", listed())
        run("stop", "pc-live")


class Parent(unittest.TestCase):
    """--parent resolves the coordinator's name to its address at start, so a later rename cannot strand the peer."""

    @classmethod
    def setUpClass(cls):
        cls.h = FAKE / "parent"
        (cls.h / ".claude" / "sessions").mkdir(parents=True)
        (cls.h / ".claude-work" / "sessions").mkdir(parents=True)
        cls.sock = cls.h / "work.sock"
        cls.sock.touch()
        rec = {"pid": os.getpid(), "sessionId": "sid-w", "name": "s-work", "messagingSocketPath": str(cls.sock)}
        (cls.h / ".claude-work" / "sessions" / "1.json").write_text(json.dumps(rec))
        cls.env = {"HOME": str(cls.h), "CLAUDE_CONFIG_DIR": ""}

    def test_pins_the_parents_uds_address(self):
        start("pc-child", "--parent", "s-work", **self.env)
        self.assertIn(f'SendMessage to "uds:{self.sock}"', out("screen", "pc-child", "5000").replace("\n", ""))
        run("stop", "pc-child")

    def test_refuses_a_parent_no_live_session_holds(self):
        r = start("pc-orphan", "--parent", "s-gone", **self.env)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("pc-orphan", listed())

    def test_refuses_a_parent_name_two_sessions_hold(self):
        twin = self.h / ".claude" / "sessions" / "2.json"
        twin.write_text((self.h / ".claude-work" / "sessions" / "1.json").read_text())
        try:
            r = start("pc-twin", "--parent", "s-work", **self.env)
        finally:
            twin.unlink()
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("pc-twin", listed())


class Drive(unittest.TestCase):
    def test_type_right_after_start_waits_for_the_input_prompt(self):
        run("start", "pc-slow", "--cwd", str(FAKE))
        t0 = time.time()
        run("type", "pc-slow", "late hello")
        self.assertGreaterEqual(time.time() - t0, 2)
        self.assertIn("late hello", out("screen", "pc-slow"))
        run("stop", "pc-slow")

    def test_a_peer_stays_on_the_callers_claude_account(self):
        start("pc-cfg", CLAUDE_CONFIG_DIR=str(FAKE / "cfg"))
        self.assertIn(f"cfg={FAKE / 'cfg'}", out("screen", "pc-cfg"))
        run("stop", "pc-cfg")

    def test_start_account_goes_to_the_launcher_first(self):
        exe(FAKE / "launch", '#!/bin/sh\necho first=$1\n[ "$1" = alteos ] && shift\nexec claude "$@"\n')
        start("pc-acct", "--account", "alteos", CLAUDE_LAUNCHER=str(FAKE / "launch"))
        self.assertIn("first=alteos", out("screen", "pc-acct"))
        run("stop", "pc-acct")

    def test_move_resumes_the_same_session_under_the_same_name_and_arguments_on_the_launchers_pick(self):
        exe(FAKE / "launch", '#!/bin/sh\necho first=$1\n[ "$1" = alteos ] && shift\nexec claude "$@"\n')
        start("pc-move", "--account", "alteos", "--add-dir", "/tmp/a $HOME b", CLAUDE_LAUNCHER=str(FAKE / "launch"))
        sid = re.search(r"--session-id (\S+)", out("screen", "pc-move")).group(1)
        r = run("move", "pc-move", HOME=str(FAKE))
        self.assertTrue((FAKE / f".claude/handoff/restart-{sid}").exists(), "marked for a session viewer")
        time.sleep(1)
        after = out("screen", "pc-move")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("first=-n", after)
        self.assertIn(f"-n pc-move --resume {sid} ", after)
        self.assertIn("--add-dir /tmp/a $HOME b", after)
        self.assertIn("pc-move alive", listed())
        run("stop", "pc-move")

    def test_a_peer_never_carries_the_handoff_token_of_the_cc_session_that_started_it(self):
        exe(FAKE / "launch-env", '#!/bin/sh\necho "token=${CC_HANDOFF:-none}"\nexec claude "$@"\n')
        # the tmux server keeps the environment of the start that made it
        subprocess.run(["tmux", "-L", SOCK, "kill-server"], capture_output=True)
        start("pc-token", CLAUDE_LAUNCHER=str(FAKE / "launch-env"), CC_HANDOFF="parent-token")
        self.assertIn("token=none", out("screen", "pc-token"))
        run("stop", "pc-token")


class Rebirth(unittest.TestCase):
    """A session restarts itself, conversation and model kept, and only once its turn has ended."""

    def setUp(self):
        self.h = Path(tempfile.mkdtemp(dir=FAKE))
        self.rec, self.sid = self.h / ".claude/sessions", f"sid-{self.h.name}"
        self.rec.mkdir(parents=True)
        (self.h / ".claude/projects/w").mkdir(parents=True)
        replies = [{"model": "claude-fable-9", "usage": {}}, {"model": "<synthetic>", "usage": {}}]
        (self.h / f".claude/projects/w/{self.sid}.jsonl").write_text(
            "".join(json.dumps({"type": "assistant", "message": m}) + "\n" for m in replies)
        )
        # ps names a process after the file it ran: a shell called claude stands for the session
        (self.h / "bin").mkdir()
        (self.h / "bin/claude").symlink_to("/bin/sh")

    def session(self, *args: str, **env: str) -> subprocess.Popen:
        """A stand-in claude that runs `peerctl rebirth` as its Bash tool would, then stays open."""
        recorded = "until [ -f $HOME/.claude/sessions/$$.json ]; do sleep 0.1; done"
        script = f"{recorded}; {sys.executable} {P} rebirth {' '.join(args)}; while :; do sleep 0.2; done"
        e = {k: v for k, v in os.environ.items() if k not in ("TMUX", "TMUX_PANE", "CC_HANDOFF")}
        p = subprocess.Popen(
            [str(self.h / "bin/claude"), "-c", script],
            env={**e, "HOME": str(self.h), "CLAUDE_CONFIG_DIR": "", **env},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        self.addCleanup(p.kill)
        self.status(p.pid, "busy")
        return p

    def status(self, pid: int, status: str) -> None:
        new = self.h / f"{pid}.new"
        new.write_text(json.dumps({"pid": pid, "sessionId": self.sid, "status": status}))
        new.replace(self.rec / f"{pid}.json")

    def test_a_cc_session_ends_after_its_turn_and_leaves_cc_the_account_the_model_and_a_prompt(self):
        p = self.session("work", CC_HANDOFF="tok", CLAUDE_LAUNCHER="/launch", CLAUDE_ACCOUNTS="home work")
        time.sleep(4)
        self.assertIsNone(p.poll(), "ended in the middle of its turn")
        self.status(p.pid, "idle")
        self.assertEqual(p.wait(timeout=20), -15)
        first, account, *args = (self.h / ".claude/handoff/tok").read_text().splitlines()
        self.assertEqual(first.split()[0], self.sid)
        self.assertGreater(int(first.split()[1]), time.time())
        self.assertEqual((account, args[:2], len(args)), ("work", ["--model", "claude-fable-9"], 3))
        self.assertTrue((self.h / f".claude/handoff/restart-{self.sid}").exists(), "marked for a session viewer")

    def refused(self, *args: str, **env: str) -> str:
        """What a rebirth that must leave its idle session open printed."""
        p = self.session(*args, **env)
        self.status(p.pid, "idle")
        time.sleep(4)
        self.assertIsNone(p.poll())
        p.kill()
        return p.communicate()[0]

    def test_a_session_nothing_can_restart_stays_open_and_gets_its_whole_resume_line(self):
        self.assertIn(f"/launch work --resume {self.sid}", self.refused("work", CLAUDE_LAUNCHER="/launch"))

    def test_an_account_no_launcher_can_start_leaves_the_session_open(self):
        known = {"CC_HANDOFF": "tok", "CLAUDE_LAUNCHER": "/launch", "CLAUDE_ACCOUNTS": "home work"}
        self.assertIn("home work", self.refused("wrok", **known))
        self.assertIn("CLAUDE_LAUNCHER", self.refused("work", CC_HANDOFF="tok"))
        self.assertFalse((self.h / ".claude/handoff").exists())

    def test_a_session_in_a_shell_window_beside_the_peers_is_no_peer(self):
        start("pc-beside")
        fmt = "#{pane_id} #{socket_path}"
        r = subprocess.run(
            ["tmux", "-L", SOCK, "new-window", "-d", "-P", "-F", fmt, "-t", "=peers", "-n", "shell"],
            capture_output=True,
            text=True,
        )
        pane, sock = r.stdout.split()
        inside = {"TMUX": f"{sock},1,0", "TMUX_PANE": pane, "CLAUDE_LAUNCHER": "/launch"}
        plain, cc = self.session("work", **inside), self.session("work", CC_HANDOFF="tok", **inside)
        for p in (plain, cc):
            self.status(p.pid, "idle")
        self.assertEqual(cc.wait(timeout=20), -15)
        self.assertIsNone(plain.poll())
        plain.kill()
        self.assertIn(f"work --resume {self.sid}", plain.communicate()[0])
        run("stop", "pc-beside")

    def test_a_peer_comes_back_under_its_name_on_the_named_account_in_the_conversation_it_holds_now(self):
        launch = FAKE / "launch-work"
        exe(launch, '#!/bin/sh\necho first=$1\n[ "$1" = work ] && shift\nexec claude "$@"\n')
        # the session's record names another id than the peer's start, as after a /clear
        start("pc-reborn", CLAUDE_LAUNCHER=str(launch))
        fmt = "#{window_name} #{pane_id} #{socket_path}"
        panes = subprocess.run(
            ["tmux", "-L", SOCK, "list-panes", "-s", "-t", "peers", "-F", fmt], capture_output=True, text=True
        ).stdout
        pane, sock = re.search(r"^pc-reborn (\S+) (\S+)$", panes, re.M).groups()
        p = self.session("work", TMUX=f"{sock},1,0", TMUX_PANE=pane, CLAUDE_LAUNCHER=str(launch))
        self.status(p.pid, "idle")
        for _ in range(60):
            if "restarted" in (after := out("screen", "pc-reborn", "5000")):
                break
            time.sleep(1)
        p.kill()
        p.communicate()
        self.assertIn("first=work", after)
        self.assertIn(f"-n pc-reborn --resume {self.sid} ", after)
        self.assertTrue((self.h / f".claude/handoff/restart-{self.sid}").exists(), "marked for a session viewer")
        self.assertIn("restarted", after)
        run("stop", "pc-reborn")


class Hook(unittest.TestCase):
    """PEERCTL_HOOK gives the peer its variables, hears each start and focus, and adds its line to the start's."""

    def test_the_hook_hears_the_start_and_the_focus_and_the_peer_carries_its_variables(self):
        log = FAKE / "hook.log"
        exe(
            FAKE / "hook",
            f'#!/bin/sh\necho "$*" >> {log}\n'
            f'[ "$1" = env ] && echo CLAUDE_CONFIG_DIR=/hooked\n[ "$1" = start ] && echo "tab opened"\nexit 0\n',
        )
        r = start("pc-hook", PEERCTL_HOOK=str(FAKE / "hook"))
        self.assertIn("; tab opened", r.stdout)
        self.assertIn("cfg=/hooked", out("screen", "pc-hook"))
        run("focus", "pc-hook", PEERCTL_HOOK=str(FAKE / "hook"))
        lines = log.read_text().splitlines()
        self.assertEqual(lines[:2], ["env", f"start pc-hook {SOCK}"])
        self.assertTrue(lines[2].startswith(f"focus pc-hook {SOCK}"), lines)
        run("stop", "pc-hook")

    def test_a_failing_hook_never_stops_the_peer(self):
        exe(FAKE / "bad-hook", "#!/bin/sh\nexit 1\n")
        r = start("pc-badhook", PEERCTL_HOOK=str(FAKE / "bad-hook"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pc-badhook alive", listed())
        run("stop", "pc-badhook")


class Stop(unittest.TestCase):
    def test_a_peer_leaves_on_exit_and_its_window_goes(self):
        start("pc-exit")
        self.assertIn("exited on /exit", out("stop", "pc-exit"))
        self.assertNotIn("pc-exit", listed())

    def test_a_peer_that_ignores_exit_is_killed(self):
        start("pc-hang")
        self.assertIn("stopped by kill-window", out("stop", "pc-hang"))
        self.assertNotIn("pc-hang", listed())

    def test_a_crashed_peer_stays_listed_dead_with_its_output_and_its_name_starts_again(self):
        start("pc-crash")
        self.assertIn("pc-crash dead", listed())
        self.assertIn("fake claude", out("screen", "pc-crash"))
        self.assertIn("exited", out("watch", "pc-crash", "", "1"))
        self.assertEqual(start("pc-crash").returncode, 0)
        self.assertIn("had exited", out("stop", "pc-crash"))


class Watch(unittest.TestCase):
    def test_returns_at_a_permission_prompt(self):
        start("pc-prompt")
        self.assertIn("permission prompt", out("watch", "pc-prompt", "", "1"))
        run("key", "pc-prompt", "esc")
        run("stop", "pc-prompt")

    def test_returns_when_the_file_is_written(self):
        start("pc-file")
        (FAKE / "done.txt").write_text("done")
        self.assertIn(f"wrote {FAKE / 'done.txt'}", out("watch", "pc-file", str(FAKE / "done.txt"), "1"))
        run("stop", "pc-file")

    def test_waits_while_a_background_agent_runs_and_returns_when_the_turn_ends(self):
        start("pc-bg")
        sid = re.search(r"--session-id (\S+)", out("screen", "pc-bg")).group(1)
        cfg = FAKE / "cfg-bg"
        t = cfg / "projects" / "w" / f"{sid}.jsonl"
        t.parent.mkdir(parents=True)
        turn = {"type": "system", "subtype": "turn_duration", "pendingBackgroundAgentCount": 1}
        t.write_text(json.dumps(turn) + "\n")
        self.assertIn("still working", out("watch", "pc-bg", "", "0.2", CLAUDE_CONFIG_DIR=str(cfg)))
        t.write_text(json.dumps({**turn, "pendingBackgroundAgentCount": 0}) + "\n")
        self.assertIn("ended its turn", out("watch", "pc-bg", "", "0.2", CLAUDE_CONFIG_DIR=str(cfg)))
        run("stop", "pc-bg")


class Run(unittest.TestCase):
    """run is a headless peer: no window, no hook, and its last result and every denial come back on its exit."""

    def test_runs_headless_and_reports_the_last_result_and_every_denial(self):
        log, hooklog = FAKE / "runs" / "r.jsonl", FAKE / "run-hook.log"
        exe(FAKE / "run-hook", f'#!/bin/sh\necho "$*" >> {hooklog}\n')
        r = run(
            "run",
            "pc-run",
            "--log",
            str(log),
            "--cwd",
            str(FAKE),
            "review pc-deny",
            PEERCTL_HOOK=str(FAKE / "run-hook"),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("got review pc-deny", r.stdout)
        self.assertNotIn("first turn", r.stdout)
        self.assertIn("denied: 2", r.stdout)
        self.assertIn('Bash {"command": "rm x"}', r.stdout)
        self.assertIn(" --permission-prompts none ", log.read_text())
        self.assertFalse(hooklog.exists())
        self.assertNotIn("pc-run", listed())

    def test_names_the_account_the_launcher_picked(self):
        exe(FAKE / "launch-run", '#!/bin/sh\necho "claude-account: $1" >&2\nshift\nexec claude "$@"\n')
        r = run("run", "pc-acct-run", "--account", "work", "--log", str(FAKE / "a.jsonl"), "hi",
                CLAUDE_LAUNCHER=str(FAKE / "launch-run"))  # fmt: skip
        self.assertIn("claude-account: work", r.stderr)
        self.assertIn("got hi", r.stdout)

    def test_a_run_past_its_minutes_is_killed_and_fails(self):
        r = run("run", "pc-slowrun", "--minutes", "0.05", "--log", str(FAKE / "s.jsonl"), "pc-slowrun")
        self.assertIn("killed after the timeout, no result", r.stdout)
        self.assertNotEqual(r.returncode, 0)

    def test_stopping_the_run_stops_its_claude(self):
        pidfile = FAKE / "slowrun.pid"
        cmd = [sys.executable, P, "run", "pc-stop", "--log", str(FAKE / "stop.jsonl"), "pc-slowrun"]
        p = subprocess.Popen(cmd, env={**os.environ, "PC_PIDFILE": str(pidfile)}, stdout=subprocess.DEVNULL)
        for _ in range(100):
            if pidfile.exists() and pidfile.read_text().strip():
                break
            time.sleep(0.1)
        p.terminate()
        self.assertNotEqual(p.wait(timeout=30), 0)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(pidfile.read_text()), 0)

    def test_runs_a_probe_on_haiku(self):
        opts = ("--model", "haiku", "--probe", "a hook fires", "--log", str(FAKE / "probe.jsonl"))
        self.assertIn("got hi", run("run", "pc-probe", *opts, "hi").stdout)

    def test_refuses_a_haiku_run_or_an_unknown_option_before_it_starts(self):
        for opts in (["--model", "haiku"], ["--effrot", "high"]):
            log = FAKE / "refused.jsonl"
            self.assertNotEqual(run("run", "pc-x", "--log", str(log), *opts, "hi").returncode, 0, opts)
            self.assertFalse(log.exists(), opts)


class Sessions(unittest.TestCase):
    """sessions lists only the sessions SendMessage can reach, from every account's config dir."""

    @classmethod
    def setUpClass(cls):
        h = cls.h = FAKE / "acct"
        for d in (".claude/sessions", ".claude-work/sessions", "socks"):
            (h / d).mkdir(parents=True)
        for s in ("1", "2", "3"):
            (h / "socks" / f"{s}.sock").touch()
        me = os.getpid()
        recs = {
            ".claude/sessions/1.json": {"pid": me, "sessionId": "sid-home", "name": "s-home", "status": "idle", "cwd": "/w", "messagingSocketPath": f"{h}/socks/1.sock"},
            ".claude-work/sessions/2.json": {"pid": me, "sessionId": "sid-work", "name": "s-work", "status": "busy", "cwd": "/w", "messagingSocketPath": f"{h}/socks/2.sock"},
            ".claude-work/sessions/3.json": {"pid": 999999, "name": "s-dead", "messagingSocketPath": f"{h}/socks/3.sock"},
            ".claude-work/sessions/4.json": {"pid": me, "name": "s-nosock"},
            ".claude-work/sessions/5.json": {"pid": me, "name": "s-gonesock", "messagingSocketPath": f"{h}/socks/gone.sock"},
            ".claude-work/sessions/6.json": ["not a record"],
            ".claude-work/sessions/7.json": {"pid": "x", "name": "s-badpid"},
        }  # fmt: skip
        for p, rec in recs.items():
            (h / p).write_text(json.dumps(rec))
        (h / ".claude-shared").mkdir()
        (h / ".claude-shared" / "sessions").symlink_to(h / ".claude" / "sessions")
        cls.env = {"HOME": str(h), "CLAUDE_CONFIG_DIR": ""}

    def test_lists_only_live_reachable_sessions_of_every_account_once(self):
        lines = out("sessions", **self.env).splitlines()
        self.assertEqual(
            sorted(lines),
            [
                f"s-home\t.claude\tidle\t/w\tuds:{self.h}/socks/1.sock\tsid-home",
                f"s-work\t.claude-work\tbusy\t/w\tuds:{self.h}/socks/2.sock\tsid-work",
            ],
        )

    def test_a_name_gives_its_address_and_an_unknown_name_fails(self):
        self.assertEqual(out("sessions", "s-work", **self.env).strip(), f"uds:{self.h}/socks/2.sock")
        self.assertNotEqual(run("sessions", "s-gone", **self.env).returncode, 0)


class Context(unittest.TestCase):
    def test_counts_the_last_requests_input_cache_read_and_cache_write(self):
        t = FAKE / "t.jsonl"
        usage = {"input_tokens": 100, "cache_read_input_tokens": 300, "cache_creation_input_tokens": 50}
        t.write_text(json.dumps({"type": "assistant", "message": {"usage": usage}}) + "\n")
        self.assertIn("450 of 1000 tokens", out("context", str(t), "1000"))

    def test_a_message_claude_code_wrote_itself_does_not_read_as_an_empty_context(self):
        t = FAKE / "limit.jsonl"
        real = {"model": "m", "usage": {"input_tokens": 450}}
        own = {"model": "<synthetic>", "usage": {"input_tokens": 0}}
        t.write_text("".join(json.dumps({"type": "assistant", "message": m}) + "\n" for m in (real, own)))
        self.assertIn("450 of 1000 tokens", out("context", str(t), "1000"))

    def test_self_finds_this_sessions_transcript_in_any_account(self):
        h = FAKE / "ctx"
        t = h / ".claude-work" / "projects" / "-w" / "sid-me.jsonl"
        t.parent.mkdir(parents=True)
        t.write_text(json.dumps({"type": "assistant", "message": {"usage": {"input_tokens": 10}}}) + "\n")
        r = out("context", "self", "1000", HOME=str(h), CLAUDE_CONFIG_DIR="", CLAUDE_CODE_SESSION_ID="sid-me")
        self.assertIn("10 of 1000 tokens", r)


class Program(unittest.TestCase):
    def test_peerctl_runs_by_name_from_a_folder_without_the_part(self):
        part = Path(__file__).resolve().parents[3]
        links, elsewhere = FAKE / "links", FAKE / "elsewhere"
        links.mkdir()
        elsewhere.mkdir()
        for p in tomllib.loads((part / "part.toml").read_text()).get("program", []):
            (links / p["name"]).symlink_to(part / p["path"])
        peerctl = shutil.which("peerctl", path=str(links))
        self.assertIsNotNone(peerctl)
        env = os.environ | {"PEERCTL_SOCKET": SOCK}
        r = subprocess.run([peerctl, "list"], cwd=elsewhere, env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
