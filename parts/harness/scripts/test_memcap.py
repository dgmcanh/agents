"""The memory cap kills a run whose process group grows past the limit, and passes a run under it through unchanged."""

import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest

MEMCAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memcap.py")
GROW = "b = bytearray(400 * 1024 * 1024); b[::4096] = b'x' * len(b[::4096]); import time; time.sleep(30)"


def cap(mb, *cmd):
    return subprocess.run([sys.executable, MEMCAP, str(mb), "--", *cmd], capture_output=True, text=True, timeout=60)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


class MemCap(unittest.TestCase):
    def test_a_grandchild_past_the_limit_is_killed(self):
        p = cap(100, "sh", "-c", f'{sys.executable} -c "{GROW}"; true')
        self.assertEqual(p.returncode, 137)
        self.assertIn("memcap: killed", p.stderr)

    def test_a_run_under_the_limit_keeps_its_exit_code(self):
        p = cap(500, "sh", "-c", "echo hi; exit 3")
        self.assertEqual((p.returncode, p.stdout), (3, "hi\n"))
        self.assertEqual(cap(500, "true").returncode, 0)

    def test_a_command_killed_by_a_signal_exits_as_a_shell_reports_it(self):
        self.assertEqual(cap(500, "sh", "-c", "kill -TERM $$").returncode, 143)

    def test_stopping_memcap_stops_its_command(self):
        pidfile = tempfile.mktemp()
        m = subprocess.Popen([sys.executable, MEMCAP, "500", "--", "sh", "-c", f"echo $$ > {pidfile}; sleep 30; true"])
        for _ in range(100):
            if os.path.exists(pidfile) and open(pidfile).read().strip():
                break
            time.sleep(0.05)
        child = int(open(pidfile).read())
        m.send_signal(signal.SIGTERM)
        m.wait(timeout=10)
        for _ in range(40):
            if not alive(child):
                break
            time.sleep(0.05)
        self.assertFalse(alive(child))


if __name__ == "__main__":
    unittest.main()
