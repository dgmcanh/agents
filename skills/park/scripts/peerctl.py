#!/usr/bin/env -S uv run --script
"""Start, drive, measure and stop interactive Claude Code peer sessions, each a tmux window; usage in the park skill, references/rebirth.md."""

import glob, json, os, re, shlex, shutil, signal, subprocess, sys, time, urllib.parse, uuid

SOCKET = os.environ.get("PEERCTL_SOCKET", "peerctl")
SESSION = "peers"
KEYS = {"esc": "Escape", "enter": "Enter", "up": "Up", "down": "Down"}
USAGE = f"""usage: peerctl.py <command> ...
  start <name> [--model M] [--effort E] [--tools T] [--cwd DIR] [--agent ROLE] [--add-dir DIR] [--parent NAME]   start a peer as a window of tmux session {SESSION}
  type <name> <text>         type text, then Enter
  key <name> esc|enter|up|down
  screen <name> [chars]      the tail of the peer's window, plain text
  context <name|transcript> [window]    context in use, from the peer's transcript or the transcript file given (window default 200000)
  watch <name> [file] [minutes]   wait until the peer stops at a permission prompt, exits, or writes file (default 90 min)
  focus <name>               make the peer the current window of whoever is attached
  stop <name>                /exit, then kill the window after 15 s
  exit <name> [seconds]      /exit typed into the peer after seconds (default 3) by a detached process: a session closes itself with it
  close-tab                  a session a person started in a terminal closes that terminal tab, with no VS Code exit-code notice
  list                       every peer: name, alive or dead, pid
a person sits with the peers in a terminal: tmux -L {SOCKET} attach -t {SESSION}
under VS Code with the peer-tabs extension, a peer gets its own terminal tab, and so do the peers it starts"""
OPTS = ("--model", "--effort", "--tools", "--cwd", "--agent", "--add-dir", "--parent")


def tmux(*args, check=True):
    r = subprocess.run(["tmux", "-L", SOCKET, *args], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"tmux {args[0]}: {r.stderr.strip()}")
    return r


def windows():
    """name -> (window id, dead, pid, start command) in session peers; empty when there is no server."""
    fmt = "#{window_name}\t#{window_id}\t#{pane_dead}\t#{pane_pid}\t#{pane_start_command}"
    r = tmux("list-windows", "-t", f"={SESSION}", "-F", fmt, check=False)
    out = {}
    for line in r.stdout.splitlines():
        n, wid, dead, pid, cmd = line.split("\t", 4)
        out[n] = (wid, dead == "1", pid, cmd)
    return out


def state(name):
    w = windows().get(name)
    return None if w is None else "dead" if w[1] else "alive"


def win(name):
    # a name target falls back to the current window when it matches nothing: use the id
    w = windows().get(name)
    if not w:
        sys.exit(f"{name}: no window")
    return w[0]


def peer_tabs():
    return os.environ.get("TERM_PROGRAM") == "vscode" and bool(
        glob.glob(os.path.expanduser("~/.vscode/extensions/canhdm.peer-tabs-*"))
    )


def tabs_on():
    """A VS Code terminal tab per peer: inside a tabbed chain, or under VS Code with the peer-tabs extension installed."""
    return os.environ.get("PEERCTL_TABS") == "1" or peer_tabs()


def start(name, o):
    if not shutil.which("tmux"):
        sys.exit("tmux not found: brew install tmux")
    cwd = os.path.abspath(o["--cwd"])
    tabs = tabs_on()
    cmd = ["env", "-u", "CLAUDE_CODE_CHILD_SESSION"] + (["PEERCTL_TABS=1"] if tabs else [])
    cmd += ["claude", "-n", name, "--session-id", str(uuid.uuid4()), "--model", o["--model"]]
    for flag in ("--effort", "--agent", "--add-dir"):
        if o[flag]:
            cmd += [flag, o[flag]]
    if o["--parent"]:
        cmd += [
            "--append-system-prompt",
            f'You are the peer session "{name}". The session "{o["--parent"]}" started you and coordinates you. '
            f'Send it your results, and anything a person asks you to pass to the session that started you, with SendMessage to "{o["--parent"]}".',
        ]
    # --allowedTools takes many values: keep it last so it swallows nothing
    if o["--tools"]:
        cmd += ["--allowedTools", o["--tools"]]
    if tmux("has-session", "-t", f"={SESSION}", check=False).returncode:
        tmux("new-session", "-d", "-s", SESSION, "-x", "160", "-y", "50", "-c", cwd)
        tmux("set-option", "-g", "mouse", "on")
        tmux("set-option", "-g", "focus-events", "on")
        # a peer that dies keeps its window and its last screen; a clean /exit closes it
        tmux("set-option", "-g", "remain-on-exit", "failed")
    if state(name) == "dead":
        tmux("kill-window", "-t", win(name))
    tmux("new-window", "-d", "-t", f"={SESSION}", "-n", name, "-c", cwd, shlex.join(cmd))
    # with nobody attached, the next attach lands on this peer; an attached person keeps their window
    if not tmux("list-clients", "-t", f"={SESSION}", check=False).stdout.strip():
        tmux("select-window", "-t", win(name))
    tab = ""
    if tabs:
        # the peer-tabs extension (../vscode-peer-tabs/) opens a terminal tab on the window
        subprocess.run(
            ["open", "-g", f"vscode://canhdm.peer-tabs/open?name={urllib.parse.quote(name)}&socket={SOCKET}"]
        )
        tab = "; VS Code tab opened"
    print(f"{name}: window {name} of session {SESSION}; a person joins with: tmux -L {SOCKET} attach -t {SESSION}{tab}")


def send(name, *keys):
    tmux("send-keys", "-t", win(name), *keys)


def screen(name, n):
    r = tmux("capture-pane", "-p", "-J", "-S", "-", "-t", win(name))
    return "\n".join(line.rstrip() for line in r.stdout.splitlines() if line.strip())[-n:]


def transcript(name):
    r = tmux("display", "-p", "-t", win(name), "#{pane_start_path}\t#{pane_start_command}")
    cwd, cmd = r.stdout.rstrip("\n").split("\t", 1)
    sid = re.search(r"--session-id (\S+)", cmd)
    p = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", cwd) + f"/{sid and sid.group(1)}.jsonl")
    return p if sid and os.path.isfile(p) else None


def context(name, window):
    p = name if os.path.isfile(name) else transcript(name)
    if not p:
        return print(f"{name}: no transcript yet")
    last = None
    for line in open(p):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") == "assistant" and (e.get("message") or {}).get("usage"):
            last = e["message"]["usage"]
    if not last:
        return print(f"{name}: no request yet")
    used = sum(last.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    print(f"{name}: {used} of {window} tokens in context ({100 * used / window:.1f}%), transcript {p}")


def stop(name):
    s = state(name)
    if s is None:
        return print(f"{name}: no window")
    how = "had exited"
    if s == "alive":
        send(name, "-l", "/exit")
        time.sleep(0.5)
        send(name, "Enter")
        how = "exited on /exit"
        for _ in range(30):
            if state(name) != "alive":
                break
            time.sleep(0.5)
        else:
            how = "stopped by kill-window"
    if state(name) is not None:
        tmux("kill-window", "-t", win(name))
    print(f"{name}: {how}, window removed")


def leave(name, seconds):
    """/exit typed into the peer after a delay, by a detached process, so a session can close itself once its turn ends."""
    wid = win(name)
    keys = f"sleep {seconds}; tmux -L {SOCKET} send-keys -t {wid} -l /exit; sleep 0.5; tmux -L {SOCKET} send-keys -t {wid} Enter"
    subprocess.Popen(
        ["sh", "-c", keys],
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"{name}: /exit arrives in {seconds:g} s")


def parent(pid):
    """(parent pid, command name) of a process, or None once it is gone."""
    r = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True)
    ppid, _, comm = r.stdout.strip().partition(" ")
    return (int(ppid), os.path.basename(comm.strip()).lstrip("-")) if ppid else None


def close_tab():
    """Ends the claude process above this one together with its terminal tab: VS Code closes the tab, else SIGHUP to the tab's shell."""
    claude = os.getppid()
    while claude > 1 and (up := parent(claude)) and up[1] != "claude":
        claude = up[0]
    up = parent(claude) if claude > 1 else None
    if not up or up[1] != "claude":
        sys.exit("close-tab: no claude process above this one")
    shell = up[0]
    if (parent(shell) or (0, ""))[1] not in ("zsh", "bash"):
        # no shell around claude: end claude alone
        return os.kill(claude, signal.SIGTERM)
    if peer_tabs():
        # a tab VS Code disposes shows no exit-code notice; a shell killed by a signal does
        subprocess.run(["open", "-g", f"vscode://canhdm.peer-tabs/close?pid={shell}"])
        for _ in range(50):
            if parent(shell) is None:
                return
            time.sleep(0.1)
    os.kill(shell, signal.SIGHUP)


def watch(name, path, minutes):
    for _ in range(int(minutes * 6)):
        if state(name) != "alive":
            return print(f"{name}: exited")
        if path and os.path.exists(path) and os.path.getsize(path):
            return print(f"{name}: wrote {path}")
        tail = screen(name, 2500)
        if "Do you want" in tail:
            return print(
                f"{name}: waits at a permission prompt; never approve it for the person: `key {name} esc` and re-brief, "
                f"or the person answers it attached\n{tail[-1200:]}"
            )
        time.sleep(10)
    print(f"{name}: still working after {minutes} min")


def main(a):
    if not a or a[0] in ("-h", "--help"):
        sys.exit(USAGE)
    op, rest = a[0], a[1:]
    if op == "start":
        o = {
            "--model": "opus",
            "--effort": "",
            "--tools": "",
            "--cwd": os.getcwd(),
            "--agent": "",
            "--add-dir": "",
            "--parent": os.environ.get("PEERCTL_PARENT", ""),
        }
        if not rest or rest[0].startswith("-") or state(rest[0]) == "alive":
            sys.exit("start needs a new peer name first, before any option\n" + USAGE)
        name = rest.pop(0)
        while rest:
            k = rest.pop(0)
            if k not in OPTS or not rest:
                sys.exit(f"unknown option or missing value: {k}\n" + USAGE)
            o[k] = rest.pop(0)
        if "haiku" in o["--model"].lower():
            sys.exit("a peer never runs on haiku: pass --model opus or sonnet, or leave the opus default")
        start(name, o)
    elif op == "type":
        # the TUI takes a paste and its Enter as one paste: send the Enter apart
        send(rest[0], "-l", " ".join(rest[1:]))
        time.sleep(0.5)
        send(rest[0], "Enter")
    elif op == "key":
        send(rest[0], KEYS[rest[1]])
    elif op == "screen":
        print(screen(rest[0], int(rest[1]) if len(rest) > 1 else 1500))
    elif op == "context":
        context(rest[0], int(rest[1]) if len(rest) > 1 else 200000)
    elif op == "watch":
        watch(rest[0], rest[1] if len(rest) > 1 else "", float(rest[2]) if len(rest) > 2 else 90)
    elif op == "focus":
        tmux("select-window", "-t", win(rest[0]))
    elif op == "stop":
        stop(rest[0])
    elif op == "exit":
        leave(rest[0], float(rest[1]) if len(rest) > 1 else 3)
    elif op == "close-tab":
        close_tab()
    elif op == "list":
        for n, (_, dead, pid, cmd) in windows().items():
            if cmd:
                print(n, "dead" if dead else "alive", pid)
    else:
        sys.exit(USAGE)


if __name__ == "__main__":
    main(sys.argv[1:])
