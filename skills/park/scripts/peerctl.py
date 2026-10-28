#!/usr/bin/env -S uv run --script
"""Start, drive, measure and stop interactive Claude Code peer sessions; usage in the park skill, references/refresh.md."""

import fcntl, glob, json, os, pty, re, select, shutil, signal, struct, sys, tempfile, termios, time

STATE = os.environ.get("PEERCTL_STATE", os.path.join(tempfile.gettempdir(), "peerctl"))
KEYS = {"esc": b"\x1b", "enter": b"\r", "up": b"\x1b[A", "down": b"\x1b[B"}
USAGE = """usage: peerctl.py <command> ...
  start <name> [--model M] [--effort E] [--tools T] [--cwd DIR] [--agent ROLE] [--add-dir DIR] [--parent NAME]   start a peer on its own pty, detached
  type <name> <text>         type text, then Enter
  key <name> esc|enter|up|down
  screen <name> [chars]      the tail of the peer's terminal, escape codes stripped
  context <name|transcript> [window]    context in use, from the peer's transcript or the transcript file given (window default 200000)
  watch <name> [file] [minutes]   wait until the peer stops at a permission prompt, exits, or writes file (default 90 min)
  stop <name>                /exit, then SIGTERM after 15 s; removes the peer's state folder
  list"""
OPTS = ("--model", "--effort", "--tools", "--cwd", "--agent", "--add-dir", "--parent")


def d(name):
    return os.path.join(STATE, name)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError, TypeError:
        return False


def pids(name):
    s = open(os.path.join(d(name), "pid")).read().split()
    return int(s[1]), int(s[3])


def start(name, o):
    os.makedirs(d(name), exist_ok=True)
    cwd = os.path.abspath(o["--cwd"])
    cmd = ["claude", "-n", name, "--model", o["--model"]]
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
    open(os.path.join(d(name), "cwd"), "w").write(cwd)
    open(os.path.join(d(name), "cmd"), "w").write(json.dumps(cmd))
    if os.fork():
        time.sleep(1)
        return print(open(os.path.join(d(name), "pid")).read().strip())
    os.setsid()
    # a caller piping our output (`| head`) waits for EOF: let go of its stdio
    null = os.open(os.devnull, os.O_RDWR)
    for fd0 in (0, 1, 2):
        os.dup2(null, fd0)
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_CHILD_SESSION"}
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execvpe(cmd[0], cmd, env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))
    open(os.path.join(d(name), "pid"), "w").write(f"driver {os.getpid()} claude {pid}\n")
    log = open(os.path.join(d(name), "screen.log"), "ab")
    keys = os.path.join(d(name), "keys")
    open(keys, "wb").close()
    sent = 0
    while True:
        r, _, _ = select.select([fd], [], [], 0.3)
        if r:
            try:
                data = os.read(fd, 65536)
            except OSError:
                break
            if not data:
                break
            log.write(data)
            log.flush()
        k = open(keys, "rb").read()
        if len(k) > sent:
            os.write(fd, k[sent:])
            sent = len(k)
        if os.waitpid(pid, os.WNOHANG)[0]:
            break
    open(os.path.join(d(name), "pid"), "a").write("exited\n")
    os._exit(0)


def send(name, data):
    with open(os.path.join(d(name), "keys"), "ab") as f:
        f.write(data)


def plain(raw):
    t = raw.decode("utf8", "replace")
    t = re.sub(r"\x1b\[[0-9;?<>=]*[ -/]*[@-~]", " ", t)
    t = re.sub(r"\x1b\][^\x07]*\x07", "", t)
    t = re.sub(r"\x1b.", "", t)
    return " ".join(t.split())


def transcript(name):
    cwd = open(os.path.join(d(name), "cwd")).read()
    folder = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", cwd))
    since = os.path.getmtime(os.path.join(d(name), "cwd")) - 5
    hits = [
        p
        for p in glob.glob(os.path.join(folder, "*.jsonl"))
        if os.path.getmtime(p) >= since and f'"customTitle":"{name}"' in open(p, errors="replace").read()
    ]
    return max(hits, key=os.path.getmtime) if hits else None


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
    driver, claude = pids(name)
    send(name, b"/exit")
    time.sleep(0.5)
    send(name, b"\r")
    how = "exited on /exit"
    for _ in range(30):
        if not alive(claude):
            break
        time.sleep(0.5)
    else:
        for p in (claude, driver):
            if alive(p):
                os.kill(p, signal.SIGTERM)
        how = "stopped by SIGTERM"
    for _ in range(10):
        if not alive(driver):
            break
        time.sleep(0.5)
    shutil.rmtree(d(name), ignore_errors=True)
    print(f"{name}: {how}, state folder removed")


def watch(name, path, minutes):
    driver, claude = pids(name)
    for _ in range(int(minutes * 6)):
        if not alive(claude):
            return print(f"{name}: exited")
        if path and os.path.exists(path) and os.path.getsize(path):
            return print(f"{name}: wrote {path}")
        tail = plain(open(os.path.join(d(name), "screen.log"), "rb").read())[-2500:]
        if "Do you want" in tail:
            return print(
                f"{name}: waits at a permission prompt; never approve it, `key {name} esc` and re-brief\n{tail[-1200:]}"
            )
        time.sleep(10)
    print(f"{name}: still working after {minutes} min")


def main(a):
    if not a or a[0] in ("-h", "--help"):
        sys.exit(USAGE)
    op, rest = a[0], a[1:]
    if op == "start":
        o = {
            "--model": "claude-haiku-4-5-20251001",
            "--effort": "",
            "--tools": "",
            "--cwd": os.getcwd(),
            "--agent": "",
            "--add-dir": "",
            "--parent": os.environ.get("PEERCTL_PARENT", ""),
        }
        if not rest or rest[0].startswith("-") or os.path.exists(d(rest[0])) and alive(pids(rest[0])[1]):
            sys.exit("start needs a new peer name first, before any option\n" + USAGE)
        name = rest.pop(0)
        while rest:
            k = rest.pop(0)
            if k not in OPTS or not rest:
                sys.exit(f"unknown option or missing value: {k}\n" + USAGE)
            o[k] = rest.pop(0)
        start(name, o)
    elif op == "type":
        # the TUI takes a paste and its Enter as one paste: send the Enter apart
        send(rest[0], " ".join(rest[1:]).encode())
        time.sleep(0.5)
        send(rest[0], b"\r")
    elif op == "key":
        send(rest[0], KEYS[rest[1]])
    elif op == "screen":
        n = int(rest[1]) if len(rest) > 1 else 1500
        print(plain(open(os.path.join(d(rest[0]), "screen.log"), "rb").read())[-n:])
    elif op == "context":
        context(rest[0], int(rest[1]) if len(rest) > 1 else 200000)
    elif op == "watch":
        watch(rest[0], rest[1] if len(rest) > 1 else "", float(rest[2]) if len(rest) > 2 else 90)
    elif op == "stop":
        stop(rest[0])
    elif op == "list":
        for p in sorted(glob.glob(os.path.join(STATE, "*", "pid"))):
            s = open(p).read().split()
            print(os.path.basename(os.path.dirname(p)), "alive" if alive(int(s[3])) else "gone", " ".join(s))
    else:
        sys.exit(USAGE)


if __name__ == "__main__":
    main(sys.argv[1:])
