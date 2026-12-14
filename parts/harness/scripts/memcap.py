"""Run a command in its own process group and kill the group once its resident memory passes a limit in MB.
macOS enforces no memory rlimit (`ulimit -v` fails, RLIMIT_AS is refused), so this polls instead.
Usage: memcap.py <MB> -- <cmd...>"""

import os
import signal
import subprocess
import sys
import time


def group_rss_kb(pgid):
    pids = subprocess.run(["pgrep", "-g", str(pgid)], capture_output=True, text=True).stdout.split()
    if not pids:
        return 0
    out = subprocess.run(["ps", "-o", "rss=", "-p", ",".join(pids)], capture_output=True, text=True).stdout
    return sum(int(x) for x in out.split() if x.isdigit())


def main():
    if len(sys.argv) < 4 or sys.argv[2] != "--":
        sys.exit(__doc__.splitlines()[-1])
    limit, cmd = int(sys.argv[1]) * 1024, sys.argv[3:]
    p = subprocess.Popen(cmd, start_new_session=True)
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sig, lambda n, _: sys.exit(128 + n))
    peak = 0
    try:
        while p.poll() is None:
            peak = max(peak, group_rss_kb(p.pid))
            if peak > limit:
                print(
                    f"memcap: killed {' '.join(cmd)[:80]}: resident {peak // 1024} MB past {limit // 1024} MB",
                    file=sys.stderr,
                )
                sys.exit(137)
            time.sleep(0.05)
    finally:
        # its own session keeps the group out of reach of whatever stops memcap
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
    sys.exit(128 - p.returncode if p.returncode < 0 else p.returncode)


if __name__ == "__main__":
    main()
