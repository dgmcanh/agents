#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""peerctl's PEERCTL_HOOK for VS Code: a terminal tab per peer, opened and focused through the peer-tabs extension."""

import glob
import os
import socket
import subprocess
import sys
import urllib.parse


def tabs_on():
    """Inside a tabbed chain of peers, or in a VS Code terminal with the peer-tabs extension installed."""
    if os.environ.get("PEERCTL_TABS") == "1":
        return True
    return os.environ.get("TERM_PROGRAM") == "vscode" and bool(
        glob.glob(os.path.expanduser("~/.vscode/extensions/canhdm.peer-tabs-*"))
    )


def notify(path, query):
    """Reaches the extension of this terminal's own window on its socket; with none, the URI reaches the active window."""
    uri = f"vscode://canhdm.peer-tabs/{path}?{query}"
    if sock := os.environ.get("PEER_TABS_SOCK"):
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.settimeout(2)
                s.connect(sock)
                s.sendall(f"{uri}\n".encode())
            return
        except OSError:
            pass
    subprocess.run(["open", "-g", uri])


def main(op, *rest):
    if not tabs_on():
        return
    q = urllib.parse.quote
    if op == "env":
        print("PEERCTL_TABS=1")
        if sock := os.environ.get("PEER_TABS_SOCK"):
            print(f"PEER_TABS_SOCK={sock}")
    elif op == "start":
        name, server = rest
        notify("open", f"name={q(name)}&socket={q(server)}")
        print("VS Code tab opened")
    elif op == "focus" and rest[2:3] and rest[2]:
        name, server, caller = rest
        notify("focus", f"name={q(name)}&socket={q(server)}&from={q(caller)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
