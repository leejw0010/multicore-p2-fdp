import os
import subprocess
import time
from collections.abc import Callable
from pathlib import Path


class CommandError(RuntimeError):
    pass


class CommandStalled(CommandError):
    pass


def run(
    cmd: list[str | Path],
    cwd: Path | None = None,
    log: Path | None = None,
    timeout_s: float | None = None,
    stalled: Callable[[], bool] = lambda: False,
    poll_s: float = 30.0,
) -> dict[str, float]:
    """Run a command; return host usage of that child: wall_s, user_s, sys_s, max_rss_kb."""
    args = [str(c) for c in cmd]
    if log is None:
        subprocess.run(args, cwd=cwd, check=True, stdin=subprocess.DEVNULL)
        return {}

    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    deadline = started + timeout_s if timeout_s else float("inf")
    with log.open("w") as f:
        proc = subprocess.Popen(args, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        last_check = started
        while True:
            # wait4 reaps exactly this child and returns its own rusage (max RSS, CPU time).
            pid, status, rusage = os.wait4(proc.pid, os.WNOHANG)
            if pid == proc.pid:
                proc.returncode = os.waitstatus_to_exitcode(status)
                break
            time.sleep(1.0)
            now = time.monotonic()
            if now - last_check < poll_s:
                continue
            last_check = now
            if now > deadline:
                proc.kill()
                proc.wait()
                raise CommandError(f"{args[0]} timed out after {timeout_s:.0f} s (log: {log})") from None
            if stalled():
                proc.kill()
                proc.wait()
                raise CommandStalled(f"{args[0]} stalled (log: {log})") from None

    usage = {
        "wall_s": time.monotonic() - started,
        "user_s": rusage.ru_utime,
        "sys_s": rusage.ru_stime,
        "max_rss_kb": rusage.ru_maxrss,
    }
    if proc.returncode != 0:
        tail = "".join(log.read_text(errors="replace").splitlines(keepends=True)[-30:])
        raise CommandError(f"{' '.join(args)} exited with {proc.returncode} (log: {log})\n{tail}")
    return usage
