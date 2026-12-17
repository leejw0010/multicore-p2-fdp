"""Safety rails around gem5 runs (Problem 2).

Every gem5 process started by the pipeline goes through these guards. They hold
no matter how many orchestrators (main.py processes, containers) run at once,
because they use flock on files in the shared output directory.

* run_lock   one process per run directory. A second orchestrator that reaches
             a run already in progress skips it instead of touching the directory.
* slot       host-wide limit on concurrent gem5 processes (execution.host_max_gem5,
             default parallel_runs). Callers wait for a free slot.
* preflight  checks before gem5 starts (binary, checkpoint, disk, memory,
             variant/binary match). Raises GuardError, so nothing starts.
* postflight checks after gem5 exits, before the result is cached (markers,
             one complete stats dump, sane values, spinPark stats match the
             variant, no panic/fatal). Raises GuardError, so the result is
             not cached and the run shows up as failed.
* ledger     every event is appended to <out>/ledger.jsonl (one JSON per line).

`python3 src/gem5/guard.py [OUT_DIR]` prints the slot holders and the ledger tail.
"""

import contextlib
import fcntl
import json
import os
import re
import shutil
import socket
import sys
import time
from pathlib import Path

MIN_FREE_DISK_GIB = 5
MIN_AVAILABLE_MEM_GIB = 4
STATS_BEGIN = "---------- Begin Simulation Statistics ----------"


class GuardError(RuntimeError):
    pass


class AlreadyRunning(GuardError):
    pass


def _ledger_path(out: Path) -> Path:
    return out / "ledger.jsonl"


def ledger(out: Path, event: str, name: str, **fields) -> None:
    rec = {"t": time.strftime("%FT%T%z"), "event": event, "run": name, "pid": os.getpid(),
           "host": socket.gethostname(), **fields}
    with _ledger_path(out).open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")


@contextlib.contextmanager
def run_lock(out: Path, name: str, directory: Path):
    """Exclusive, non-blocking lock on a run directory; AlreadyRunning if held elsewhere."""
    directory.mkdir(parents=True, exist_ok=True)
    f = (directory / ".run.lock").open("a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.seek(0)
        holder = f.read().strip()
        f.close()
        ledger(out, "skip_locked", name, holder=holder)
        raise AlreadyRunning(f"{name}: already running in another process ({holder})") from None
    f.seek(0)
    f.truncate()
    f.write(f"pid {os.getpid()} on {socket.gethostname()} since {time.strftime('%FT%T%z')}\n")
    f.flush()
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


@contextlib.contextmanager
def slot(out: Path, name: str, limit: int, poll_s: float = 30.0):
    """Hold one of `limit` host-wide gem5 slots (blocks until one is free)."""
    slots = out / ".slots"
    slots.mkdir(parents=True, exist_ok=True)
    waited = False
    while True:
        for i in range(limit):
            f = (slots / f"slot{i}").open("a+")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                f.close()
                continue
            f.seek(0)
            f.truncate()
            f.write(f"{name} pid {os.getpid()} since {time.strftime('%FT%T%z')}\n")
            f.flush()
            ledger(out, "slot", name, slot=i)
            try:
                yield i
            finally:
                f.seek(0)
                f.truncate()
                f.flush()
                fcntl.flock(f, fcntl.LOCK_UN)
                f.close()
            return
        if not waited:
            ledger(out, "slot_wait", name, limit=limit)
            waited = True
        time.sleep(poll_s)


def _mem_available_gib() -> float:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 2**20
    return float("inf")


def preflight(out: Path, name: str, binary: Path, spec: dict, patches: tuple) -> None:
    problems = []
    if not (binary.is_file() and os.access(binary, os.X_OK)):
        problems.append(f"gem5 binary missing or not executable: {binary}")
    if spec.get("mode") == "restore":
        cpt = Path(spec["checkpoint_dir"]) / "m5.cpt"
        if not cpt.is_file():
            problems.append(f"checkpoint missing: {cpt}")
    for key in ("kernel", "disk"):
        if key in spec and not Path(spec[key]).is_file():
            problems.append(f"{key} missing: {spec[key]}")
    free = shutil.disk_usage(out).free / 2**30
    if free < MIN_FREE_DISK_GIB:
        problems.append(f"only {free:.1f} GiB free on {out}")
    mem = _mem_available_gib()
    if mem < MIN_AVAILABLE_MEM_GIB:
        problems.append(f"only {mem:.1f} GiB memory available")
    if spec.get("params", {}).get("spinDetector") and not patches:
        problems.append("variant sets spinDetector but uses the stock (unpatched) binary")
    ledger(out, "preflight", name, ok=not problems, problems=problems, free_gib=round(free, 1),
           mem_gib=round(mem, 1), binary=str(binary))
    if problems:
        raise GuardError(f"{name}: preflight failed: " + "; ".join(problems))


def postflight(out: Path, name: str, gem5_dir: Path, run_dir: Path, params: dict) -> dict:
    problems = []
    stats_txt = gem5_dir / "stats.txt"
    for marker in ("roi_started", "roi_complete"):
        if not (gem5_dir / marker).exists():
            problems.append(f"missing marker {marker}")
    if not (run_dir / "host.json").exists():
        problems.append("missing host.json")
    summary = {}
    if not stats_txt.is_file():
        problems.append("missing stats.txt")
    else:
        text = stats_txt.read_text(errors="replace")
        dumps = text.count(STATS_BEGIN)
        if dumps != 1 or "End Simulation Statistics" not in text:
            problems.append(f"stats.txt has {dumps} dumps (expected exactly 1 complete dump)")
        for key in ("simSeconds", "simInsts", "hostSeconds"):
            m = re.search(rf"^{key}\s+(\S+)", text, re.M)
            summary[key] = float(m.group(1)) if m else None
        if not summary.get("simSeconds") or not summary.get("simInsts"):
            problems.append(f"bad simSeconds/simInsts: {summary}")
        has_spin = ".spinPark.detections" in text
        detector = params.get("spinDetector", "none")
        if detector != "none" and not has_spin:
            problems.append(f"spinDetector={detector} but no spinPark stats")
        if detector == "none" and has_spin and re.search(r"\.spinPark\.detections\s+[1-9]", text):
            problems.append("spinDetector=none but spinPark detections > 0")
        if params.get("spinPark") is False and re.search(r"\.spinPark\.parks\s+[1-9]", text):
            problems.append("spinPark=false but parks > 0")
        if params.get("iqProbe") and not re.search(r"\.iqProbe\.cycles\s+[1-9]", text):
            problems.append("iqProbe=true but iqProbe.cycles is missing or 0")
    log = run_dir / "gem5.log"
    if log.is_file():
        bad = [ln for ln in log.read_text(errors="replace").splitlines()
               if re.match(r"\s*(panic|fatal)\b", ln) or "panic:" in ln or "fatal:" in ln]
        if bad:
            problems.append(f"gem5.log has {len(bad)} panic/fatal lines, first: {bad[0][:200]}")
    ledger(out, "postflight", name, ok=not problems, problems=problems, **summary)
    if problems:
        raise GuardError(f"{name}: postflight failed: " + "; ".join(problems))
    return summary


def status(out: Path, tail: int = 20) -> None:
    slots = sorted((out / ".slots").glob("slot*"))
    print(f"slots in {out / '.slots'}:")
    for s in slots:
        with s.open("a+") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(f, fcntl.LOCK_UN)
                state = "free"
            except BlockingIOError:
                f.seek(0)
                state = "held by " + f.read().strip()
        print(f"  {s.name}: {state}")
    path = _ledger_path(out)
    if path.exists():
        print(f"last {tail} ledger events ({path}):")
        for line in path.read_text().splitlines()[-tail:]:
            print("  " + line)


if __name__ == "__main__":
    status(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "out")
