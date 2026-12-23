#!/usr/bin/env -S uv run --script
"""Start, drive, measure and stop interactive Claude Code peer sessions, each a tmux window; usage in the peers skill, SKILL.md."""

import glob, json, os, re, shlex, shutil, signal, subprocess, sys, time, uuid

SOCKET = os.environ.get("PEERCTL_SOCKET", "peerctl")
SESSION = "peers"
KEYS = {"esc": "Escape", "enter": "Enter", "up": "Up", "down": "Down"}
USAGE = f"""usage: peerctl <command> ...
  start <name> [--model M] [--effort E] [--tools T] [--cwd DIR] [--agent ROLE] [--add-dir DIR] [--parent NAME] [--account A] [--probe WHAT]   start a peer as a window of tmux session {SESSION}; --probe names what a throwaway peer checks and lets it run on haiku
  run <name> --log FILE [--model M] [--effort E] [--cwd DIR] [--minutes N] [start's other options] <prompt>   a headless peer: claude -p, no tab, a denied call in place of a prompt; streams to FILE and blocks until it exits, then prints the result and every denial (default 90 min)
  type <name> <text>         wait for the peer's input prompt, type text, then Enter, and wait until the transcript holds the prompt
  key <name> esc|enter|up|down
  screen <name> [chars]      the tail of the peer's window, plain text
  context <name|self|transcript> [window]    context in use, from the peer's transcript, this session's, or the file given (window default 200000)
  watch <name> [file] [minutes]   wait until the peer ends its turn, stops at a permission prompt, exits, or writes file (default 90 min)
  focus <name>               make the peer the current window of whoever is attached
  stop <name>                /exit, then kill the window after 15 s
  move <name> [account]      stop, then resume the same session under the same name on that account, or the one the launcher picks now
  rebirth [account]          once this session's turn ends, restart it the same way and tell it to carry on; a session a person started needs a shell wrapper that sets CC_HANDOFF
  list                       every peer: name, alive or dead, pid
  sessions [name]            every live Claude session of every account (~/.claude*): name, config dir, status, cwd, the uds: address SendMessage takes across accounts, and the session id a board item names as its owner; with a name, only its address
a person sits with the peers in a terminal: tmux -L {SOCKET} attach -t {SESSION}
PEERCTL_HOOK names a program peerctl runs as `<hook> env` (KEY=VALUE lines the peer gets), `<hook> start <name> <socket>`
(its first line ends the start's) and `<hook> focus <name> <socket> <caller>`; a terminal's tab per peer comes from one"""
CARRY_ON = (
    "`peerctl rebirth` restarted you on {where}, with this conversation kept. If you started peers that report to you, "
    "send them your new session address. Then carry on where you stopped."
)
OPTS = ("--model", "--effort", "--tools", "--cwd", "--agent", "--add-dir", "--parent", "--account", "--probe")


def tmux(*args, check=True, input=None):
    r = subprocess.run(["tmux", "-L", SOCKET, *args], capture_output=True, text=True, input=input)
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


def hook(*args):
    """Runs the program PEERCTL_HOOK names with these arguments and gives its output; a missing or failing hook gives none."""
    if not (prog := os.environ.get("PEERCTL_HOOK")):
        return ""
    try:
        r = subprocess.run([prog, *args], capture_output=True, text=True, timeout=10)
    except OSError, subprocess.TimeoutExpired:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def claude_cmd(name, o, env=(), flags=()):
    """The peer's command line: the caller's account, its name, a fresh session id, the options, then flags."""
    # CC_HANDOFF is the token of the cc session above: a peer's limit must not hand its session to that terminal
    cmd = ["env", "-u", "CLAUDE_CODE_CHILD_SESSION", "-u", "CC_HANDOFF"]
    for var in ("PEERCTL_HOOK", "CLAUDE_CONFIG_DIR", "CLAUDE_LAUNCHER", "CLAUDE_ACCOUNTS"):
        if val := os.environ.get(var):
            cmd.append(f"{var}={val}")
    # the hook's variables come last, so they win over the ones forwarded above
    cmd += env
    # a launcher such as one that picks the Claude account must exec claude, so focus still finds the session
    launcher = os.environ.get("CLAUDE_LAUNCHER", "claude")
    # --account pins the launcher's account, as `cc <account>` does
    cmd += (
        [launcher]
        + ([o["--account"]] if o["--account"] else [])
        + ["-n", name, "--session-id", str(uuid.uuid4()), "--model", o["--model"]]
    )
    for flag in ("--effort", "--agent", "--add-dir"):
        if o[flag]:
            cmd += [flag, o[flag]]
    if parent := o["--parent"]:
        # a session can be renamed after the start: the peer keeps its uds address, which holds while it runs
        rows = [r for r in sessions() if r[0] == parent]
        if len(rows) != 1:
            sys.exit(f"--parent {parent}: {len(rows)} live sessions by that name, not 1; `sessions` lists them")
        to = rows[0][4]
        cmd += [
            "--append-system-prompt",
            f'You are the peer session "{name}". The session "{parent}" started you and coordinates you. '
            f"It may be renamed, so reach it by its address: send it your results, and anything a person asks you "
            f'to pass to the session that started you, with SendMessage to "{to}".',
        ]
    cmd += flags
    # --allowedTools takes many values: keep it last so it swallows nothing
    if o["--tools"]:
        cmd += ["--allowedTools", o["--tools"]]
    return cmd


def start(name, o):
    if not shutil.which("tmux"):
        sys.exit("tmux not found: brew install tmux")
    env = [line for line in hook("env").splitlines() if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", line)]
    open_window(name, os.path.abspath(o["--cwd"]), claude_cmd(name, o, env))


def peer_cmd(name):
    """The command open_window kept: pane_start_command comes back with tmux's own escaping. Empty for a window it did not open."""
    return tmux("show-options", "-wqv", "-t", win(name), "@peer-cmd").stdout.strip()


def check_account(account):
    """Refuse a name the launcher would hand to claude as a prompt, before any session is stopped for it."""
    if account and not os.environ.get("CLAUDE_LAUNCHER"):
        sys.exit("CLAUDE_LAUNCHER is not set, so no account can be picked")
    known = os.environ.get("CLAUDE_ACCOUNTS", "").split()
    if account.startswith("-") or (account and known and account not in known):
        sys.exit(f"no Claude account {account}" + (f"; the accounts are {' '.join(known)}" if known else ""))


def move(name, account="", sid=""):
    """Restart a live peer on the account given or the one the launcher picks, resuming sid or the session it started with."""
    check_account(account)
    if state(name) != "alive":
        sys.exit(f"{name}: no live peer")
    if not (saved := peer_cmd(name)):
        sys.exit(f"{name}: started before peerctl kept its command; stop it and start it again")
    cmd = shlex.split(saved)
    cwd = tmux("display", "-p", "-t", win(name), "#{pane_current_path}").stdout.strip()
    k = next(i for i, a in enumerate(cmd) if a in ("--session-id", "--resume"))
    sid = sid or cmd[k + 1]
    cmd[k : k + 2] = ["--resume", sid]
    # past env's -u pairs and VAR=value words sits the launcher; a pinned account follows it, before -n
    i = 1
    while cmd[i] == "-u" or "=" in cmd[i]:
        i += 2 if cmd[i] == "-u" else 1
    cmd[i + 1 : cmd.index("-n")] = [account] if account else []
    mark_restart(sid)
    stop(name)
    open_window(name, cwd, cmd)


def mark_restart(sid):
    """Leave handoff/restart-<sid> just before the session ends, so a viewer of live sessions knows it comes back."""
    folder = os.path.expanduser("~/.claude/handoff")
    os.makedirs(folder, exist_ok=True)
    open(os.path.join(folder, f"restart-{sid}"), "w").close()
    return folder


def rebirth(account):
    """Restart the session this runs in, from a detached child, since the session cannot outlive its own exit."""
    check_account(account)
    if not (found := claude_above()):
        sys.exit("rebirth: no Claude Code session above this command")
    pid = found[0]

    def record():
        for d in config_dirs():
            try:
                return json.load(open(os.path.join(d, "sessions", f"{pid}.json")))
            except OSError, ValueError:
                continue
        return {}

    if not (sid := record().get("sessionId")):
        sys.exit(f"rebirth: no session record for pid {pid}")
    # a person's own shell can be a window beside the peers, and a peer never carries the token
    token = os.environ.get("CC_HANDOFF")
    peer = None if token else peer_name()
    if not (token or peer and peer_cmd(peer)):
        line = [os.environ.get("CLAUDE_LAUNCHER", "claude"), *([account] if account else []), "--resume", sid]
        sys.exit(f"rebirth: nothing here can restart this session. The person exits it and runs:\n{shlex.join(line)}")
    where = f"the {account} account" if account else "the account the launcher picks"
    carry_on = CARRY_ON.format(where=where)
    print(f"restarts on {where} when this turn ends: end it now", flush=True)
    if os.fork():
        return
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    # one idle read can fall between two turns, so it takes 2 in a row; gives up after 10 min
    calm = 0
    for _ in range(600):
        time.sleep(1)
        rec = record()
        calm = calm + 1 if rec.get("status") in ("idle", "shell") else 0
        if calm == 2:
            break
    else:
        return
    if peer:
        move(peer, account, rec["sessionId"])
        return type_text(peer, carry_on)
    # --resume alone falls back to the default model
    p = find_transcript(rec["sessionId"])
    model = (last_reply(p) or {}).get("model") if p else None
    args = [*(["--model", model] if model else []), carry_on]
    folder = mark_restart(rec["sessionId"])
    with open(os.path.join(folder, token), "w") as f:
        f.write("\n".join([f"{rec['sessionId']} {int(time.time()) + 600}", account, *args]) + "\n")
    os.kill(pid, signal.SIGTERM)


def open_window(name, cwd, cmd):
    if tmux("has-session", "-t", f"={SESSION}", check=False).returncode:
        tmux("new-session", "-d", "-s", SESSION, "-x", "160", "-y", "50", "-c", cwd)
        tmux("set-option", "-g", "mouse", "on")
        tmux("set-option", "-g", "focus-events", "on")
        # a peer that dies keeps its window and its last screen; a clean /exit closes it
        tmux("set-option", "-g", "remain-on-exit", "failed")
    if state(name) == "dead":
        tmux("kill-window", "-t", win(name))
    tmux("new-window", "-d", "-t", f"={SESSION}", "-n", name, "-c", cwd, shlex.join(cmd))
    tmux("set-option", "-w", "-t", win(name), "@peer-cmd", shlex.join(cmd))
    # with nobody attached, the next attach lands on this peer; an attached person keeps their window
    if not tmux("list-clients", "-t", f"={SESSION}", check=False).stdout.strip():
        tmux("select-window", "-t", win(name))
    said = hook("start", name, SOCKET).splitlines()
    tab = f"; {said[0]}" if said else ""
    print(f"{name}: window {name} of session {SESSION}; a person joins with: tmux -L {SOCKET} attach -t {SESSION}{tab}")


def run(name, o, prompt):
    """A headless peer: claude -p with no tab and no prompt, waited on to its exit, its last result summed up."""
    log, minutes, cwd = os.path.abspath(o["--log"]), float(o["--minutes"]), os.path.abspath(o["--cwd"])
    if not os.path.isdir(cwd):
        sys.exit(f"--cwd {cwd}: no such folder")
    flags = ["-p", "--permission-mode", "auto", "--permission-prompts", "none", "--output-format", "stream-json"]
    cmd = claude_cmd(name, o, flags=[*flags, "--verbose"])
    sid = cmd[cmd.index("--session-id") + 1]
    os.makedirs(os.path.dirname(log), exist_ok=True)
    print(f"{name}: session {sid}, log {log}", flush=True)
    with open(log, "w") as f:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=f, text=True, cwd=cwd)

        # a stop sent to this wrapper alone, such as TaskStop's, must end claude too
        def stop(signum, _):
            p.terminate()
            p.wait()
            sys.exit(f"{name}: stopped by signal {signum}, claude ended")

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        p.stdin.write(prompt)
        p.stdin.close()
        try:
            rc = p.wait(timeout=minutes * 60)
        except subprocess.TimeoutExpired:
            p.terminate()
            p.wait()
            rc = "killed after the timeout"
    results = []
    for line in open(log):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("type") == "result":
            results.append(d)
    # a background job ends in a turn of its own, so the last result is the run's answer
    last = results[-1] if results else {}
    denied = {
        d.get("tool_use_id") or json.dumps(d): f"{d.get('tool_name')} {json.dumps(d.get('tool_input'))[:300]}"
        for r in results
        for d in r.get("permission_denials") or ()
    }
    print(
        f"{name}: exit {rc}, {last.get('subtype', 'no result')}, error {last.get('is_error')}, cost {last.get('total_cost_usd')}"
    )
    print(f"denied: {len(denied)}", *denied.values(), sep="\n  ")
    print(f"result:\n{(last.get('result') or '')[-1500:]}")
    if rc != 0 or not results:
        sys.exit(1)


def send(name, *keys):
    tmux("send-keys", "-t", win(name), *keys)


def type_text(name, text):
    for _ in range(300):
        if ready(name):
            break
        time.sleep(0.1)
    else:
        print(f"{name}: no input prompt on screen after 30 s; typing anyway")
    # the TUI takes a paste and its Enter as one paste: send the Enter apart
    before = len(turns(name))
    # typed keys of a long brief lose its head; a bracketed paste arrives whole
    target, buf = win(name), f"peerctl-{name}"
    tmux("load-buffer", "-b", buf, "-", input=text)
    tmux("paste-buffer", "-p", "-d", "-b", buf, "-t", target)
    time.sleep(0.5)
    send(name, "Enter")
    # a watch started next must not read the previous turn's end as this one's
    for _ in range(300):
        if len(turns(name)) > before and not turn_ended(name):
            break
        time.sleep(0.1)
    else:
        print(f"{name}: the prompt is not in the transcript after 30 s; check `screen {name}`")


def ready(name):
    """True once the TUI shows its input prompt: text sent before that lands in the box as one paste, its Enter included."""
    return "❯" in tmux("capture-pane", "-p", "-t", win(name)).stdout


def screen(name, n):
    r = tmux("capture-pane", "-p", "-J", "-S", "-", "-t", win(name))
    return "\n".join(line.rstrip() for line in r.stdout.splitlines() if line.strip())[-n:]


def config_dirs():
    """Every Claude account's config dir: ~/.claude, ~/.claude-<account>, and $CLAUDE_CONFIG_DIR."""
    dirs = [
        os.path.expanduser("~/.claude"),
        *glob.glob(os.path.expanduser("~/.claude-*")),
        os.environ.get("CLAUDE_CONFIG_DIR", ""),
    ]
    return [d for d in dict.fromkeys(dirs) if os.path.isdir(d)]


def find_transcript(sid):
    """The session's transcript, in whichever account's projects folder holds it."""
    hits = (p for d in config_dirs() for p in glob.glob(os.path.join(d, "projects", "*", f"{sid}.jsonl")))
    return next(hits, None)


def transcript(name):
    cmd = tmux("display", "-p", "-t", win(name), "#{pane_start_command}").stdout
    sid = re.search(r"--(?:session-id|resume) (\S+)", cmd)
    return sid and find_transcript(sid.group(1))


def turns(name):
    """The peer's transcript records that open or close a turn, oldest first; empty before the first prompt."""
    p = transcript(name)
    out = []
    for line in open(p) if p else ():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") in ("user", "assistant") or d.get("subtype") == "turn_duration":
            out.append(d)
    return out


def turn_ended(name):
    t = turns(name)
    return bool(t) and t[-1].get("subtype") == "turn_duration" and not t[-1].get("pendingBackgroundAgentCount")


def last_reply(path):
    """The model's last message in a transcript; one Claude Code wrote itself, such as a limit notice, is <synthetic>."""
    last = None
    for line in open(path):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m = e.get("message") or {}
        if e.get("type") == "assistant" and "usage" in m and m.get("model") != "<synthetic>":
            last = m
    return last


def context(name, window):
    if name == "self":
        p = find_transcript(os.environ.get("CLAUDE_CODE_SESSION_ID") or "-")
    else:
        p = name if os.path.isfile(name) else transcript(name)
    if not p:
        return print(f"{name}: no transcript yet")
    if not (last := (last_reply(p) or {}).get("usage")):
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


def parent(pid):
    """(parent pid, command name) of a process, or None once it is gone."""
    r = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True)
    ppid, _, comm = r.stdout.strip().partition(" ")
    return (int(ppid), os.path.basename(comm.strip()).lstrip("-")) if ppid else None


def claude_above():
    """(pid, parent pid) of the claude process above this one, or None."""
    pid = os.getppid()
    while pid > 1 and (up := parent(pid)) and up[1] != "claude":
        pid = up[0]
    up = parent(pid) if pid > 1 else None
    return (pid, up[0]) if up and up[1] == "claude" else None


def peer_name():
    """This session's peer name inside a peer's window, else None."""
    if os.environ.get("TMUX_PANE") and os.path.basename(os.environ.get("TMUX", "").split(",")[0]) == SOCKET:
        return tmux("display", "-p", "-t", os.environ["TMUX_PANE"], "#{window_name}").stdout.strip()


def own_terminal():
    """This session's terminal for the hook: its peer name inside a peer's window, else the pid of the shell around claude."""
    if peer := peer_name():
        return peer
    found = claude_above()
    return found and str(found[1])


def watch(name, path, minutes):
    for _ in range(int(minutes * 6)):
        if state(name) != "alive":
            return print(f"{name}: exited")
        if path and os.path.exists(path) and os.path.getsize(path):
            return print(f"{name}: wrote {path}")
        tail = screen(name, 2500)
        if turn_ended(name):
            return print(f"{name}: ended its turn and waits at its prompt\n{tail[-1200:]}")
        if "Do you want" in tail:
            return print(
                f"{name}: waits at a permission prompt; never approve it for the person: `key {name} esc` and re-brief, "
                f"or the person answers it attached\n{tail[-1200:]}"
            )
        time.sleep(10)
    print(f"{name}: still working after {minutes} min")


def sessions():
    """Live sessions from every account's config dir: ListAgents reads only its own, the uds: address reaches any."""
    out = []
    for path in sorted(
        {os.path.realpath(p) for d in config_dirs() for p in glob.glob(os.path.join(d, "sessions", "*.json"))}
    ):
        try:
            rec = json.load(open(path))
            os.kill(rec["pid"], 0)
        except ValueError, KeyError, OSError, TypeError, AttributeError:
            continue
        if (sock := rec.get("messagingSocketPath")) and os.path.exists(sock):
            account = os.path.basename(os.path.dirname(os.path.dirname(path)))
            out.append(
                (
                    rec.get("name") or "-",
                    account,
                    rec.get("status", "-"),
                    rec.get("cwd", "-"),
                    f"uds:{sock}",
                    rec.get("sessionId") or "-",
                )
            )
    return out


def check_model(o):
    if "haiku" in o["--model"].lower() and not o["--probe"]:
        sys.exit(
            "haiku does no work whose output is used: pass --model opus or sonnet, or leave the opus default; "
            'a throwaway probe, whose output nobody uses, passes --probe "<what it checks>"'
        )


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
            "--account": "",
            "--probe": "",
        }
        if not rest or rest[0].startswith("-") or rest[0] == "self" or state(rest[0]) == "alive":
            sys.exit("start needs a new peer name first, before any option\n" + USAGE)
        name = rest.pop(0)
        while rest:
            k = rest.pop(0)
            if k not in OPTS or not rest:
                sys.exit(f"unknown option or missing value: {k}\n" + USAGE)
            o[k] = rest.pop(0)
        check_model(o)
        start(name, o)
    elif op == "run":
        o = {"--model": "opus", "--effort": "", "--tools": "", "--cwd": os.getcwd(), "--agent": "", "--add-dir": "",
             "--parent": "", "--account": "", "--probe": "", "--log": "", "--minutes": "90"}  # fmt: skip
        if not rest or rest[0].startswith("-") or rest[0] == "self":
            sys.exit("run needs a peer name first, before any option\n" + USAGE)
        name = rest.pop(0)
        while rest and rest[0].startswith("--"):
            k = rest.pop(0)
            if k not in o or not rest:
                sys.exit(f"unknown option or missing value: {k}\n" + USAGE)
            o[k] = rest.pop(0)
        if not rest or not o["--log"]:
            sys.exit("run needs --log FILE and a prompt after the options\n" + USAGE)
        check_model(o)
        run(name, o, " ".join(rest))
    elif op == "type":
        type_text(rest[0], " ".join(rest[1:]))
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
        hook("focus", rest[0], SOCKET, own_terminal() or "")
    elif op == "stop":
        stop(rest[0])
    elif op == "move":
        move(*rest[:2])
    elif op == "rebirth":
        rebirth(rest[0] if rest else "")
    elif op == "list":
        for n, (_, dead, pid, cmd) in windows().items():
            if cmd:
                print(n, "dead" if dead else "alive", pid)
    elif op == "sessions":
        rows = [r for r in sessions() if not rest or r[0] == rest[0]]
        if rest and not rows:
            sys.exit(f"no live session named {rest[0]}")
        for r in rows:
            print(r[4] if rest else "\t".join(r))
    else:
        sys.exit(USAGE)


if __name__ == "__main__":
    main(sys.argv[1:])
