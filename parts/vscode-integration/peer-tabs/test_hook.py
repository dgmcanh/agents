# /// script
# requires-python = ">=3.14"
# ///
"""The hook's decisions: outside VS Code it says and opens nothing; in a VS Code terminal with the extension, or in a
tabbed chain, it hands the peer the chain and the window's socket and sends the open and focus URIs there."""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

HOOK = str(Path(__file__).with_name("hook.py"))


class Hook(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="peer-tabs-"))
        self.sock = str(self.home / "s.sock")
        self.got = []
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(self.sock)
        self.server.listen()
        threading.Thread(target=self.serve, daemon=True).start()
        # a fake `open` first on the PATH, so no URI reaches the real VS Code
        (self.home / "open").write_text(f'#!/bin/sh\necho "$*" >> {self.home / "opened"}\n')
        (self.home / "open").chmod(0o755)

    def serve(self):
        while True:
            try:
                c, _ = self.server.accept()
            except OSError:
                return
            self.got.append(c.recv(4096).decode().strip())
            c.close()

    def tearDown(self):
        self.server.close()
        shutil.rmtree(self.home, ignore_errors=True)

    def run_hook(self, *args, **env):
        base = {"HOME": str(self.home), "PATH": f"{self.home}:{os.environ['PATH']}"}
        return subprocess.run([sys.executable, HOOK, *args], capture_output=True, text=True, env={**base, **env}).stdout

    def vscode(self):
        (self.home / ".vscode/extensions/canhdm.peer-tabs-0.1.0").mkdir(parents=True)
        return {"TERM_PROGRAM": "vscode", "PEER_TABS_SOCK": self.sock}

    def test_outside_vscode_it_says_and_opens_nothing(self):
        for args in (["env"], ["start", "p1", "peerctl"], ["focus", "p1", "peerctl", "123"]):
            self.assertEqual(self.run_hook(*args, TERM_PROGRAM="iTerm.app"), "")
        self.assertEqual(self.got, [])
        self.assertFalse((self.home / "opened").exists())

    def test_vscode_without_the_extension_opens_nothing(self):
        self.assertEqual(self.run_hook("start", "p1", "peerctl", TERM_PROGRAM="vscode"), "")

    def test_in_vscode_the_peer_gets_the_chain_and_the_socket_and_the_tab_opens_in_this_window(self):
        env = self.vscode()
        self.assertEqual(self.run_hook("env", **env).split(), ["PEERCTL_TABS=1", f"PEER_TABS_SOCK={self.sock}"])
        self.assertEqual(self.run_hook("start", "p 1", "peerctl", **env), "VS Code tab opened\n")
        self.run_hook("focus", "p 1", "peerctl", "123", **env)
        self.assertEqual(
            self.got,
            [
                "vscode://canhdm.peer-tabs/open?name=p%201&socket=peerctl",
                "vscode://canhdm.peer-tabs/focus?name=p%201&socket=peerctl&from=123",
            ],
        )

    def test_a_focus_with_no_caller_moves_nothing(self):
        self.run_hook("focus", "p1", "peerctl", "", **self.vscode())
        self.assertEqual(self.got, [])

    def test_inside_a_tabbed_peer_with_no_socket_the_uri_goes_to_open(self):
        out = self.run_hook("start", "p2", "peerctl", PEERCTL_TABS="1", TERM_PROGRAM="tmux")
        self.assertEqual(out, "VS Code tab opened\n")
        self.assertEqual(
            (self.home / "opened").read_text().split(), ["-g", "vscode://canhdm.peer-tabs/open?name=p2&socket=peerctl"]
        )


if __name__ == "__main__":
    unittest.main()
