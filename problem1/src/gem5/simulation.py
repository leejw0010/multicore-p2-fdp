import fcntl
import hashlib
import json
import logging
import shutil
import time
from collections.abc import Callable
from pathlib import Path

from core import shell
from core.config import Config, Run
from gem5 import build, guard
from gem5.result import Gem5Result

log = logging.getLogger(__name__)

GUEST_SCRIPT = Path(__file__).parent / "guest" / "simulate.py"
KERNEL = "vmlinux-4.19.83"
DISK = "parsec.img"
ROOT_PARTITION = "1"
COMMAND = (
    "cd /home/gem5/parsec-benchmark; "
    "source env.sh; "
    "parsecmgmt -a run -p {benchmark} -c gcc-hooks -i simsmall -n {cores}; "
    "sleep 5; "
    "m5 exit;"
)
# Bump when the checkpoint-creation procedure changes in a way that invalidates
# existing checkpoints. Edits elsewhere in GUEST_SCRIPT do not invalidate them.
CHECKPOINT_FORMAT = "roi-start-v1"


def uses_checkpoints(config: Config) -> bool:
    return bool(config.execution.get("checkpoints", False))


def simulate(config: Config, run: Run) -> Gem5Result:
    outdir = config.run_dir(run) / "gem5"
    spec = _guest_spec(config, run)
    extra = b""
    if uses_checkpoints(config):
        ckpt_key = ensure_checkpoint(config, run.workload, run.cores)
        spec.update(mode="restore", checkpoint_dir=str(checkpoint_dir(config, run.workload, run.cores) / "cpt"))
        extra = ckpt_key.encode()
    key = _cache_key(config, run, spec, extra)
    stamp = outdir / "inputs.sha256"
    if not stamp.exists() or stamp.read_text() != key:
        # The caller (pipeline.run_one) holds guard.run_lock for this run directory.
        binary = Path(build.binary(config, run.variant.patches))
        with guard.slot(config.out, run.id, host_limit(config)):
            guard.preflight(config.out, run.id, binary, spec, run.variant.patches)
            guard.ledger(config.out, "start", run.id, binary=str(binary))
            try:
                _simulate_with_retries(config, run, spec, outdir)
            except Exception as e:
                guard.ledger(config.out, "fail", run.id, error=str(e)[:500])
                raise
        guard.postflight(config.out, run.id, outdir, config.run_dir(run), run.variant.params)
        stamp.write_text(key)
        guard.ledger(config.out, "done", run.id)
    return Gem5Result.load(outdir, run.cores, config.hardware["clock_ghz"])


def host_limit(config: Config) -> int:
    """Host-wide cap on concurrent gem5 processes, shared by every orchestrator."""
    return int(config.execution.get("host_max_gem5", config.execution["parallel_runs"]))


def host_usage(config: Config, run: Run) -> dict:
    path = config.run_dir(run) / "host.json"
    return json.loads(path.read_text()) if path.exists() else {}


# --- ROI-start checkpoints (one per workload x core count, shared by all variants/widths) ---


def checkpoint_dir(config: Config, workload: str, cores: int) -> Path:
    return config.out / "checkpoints" / workload / f"c{cores}"


def _checkpoint_spec(config: Config, workload: str, cores: int) -> dict:
    resources = config.third_party / "resources"
    return {
        "mode": "checkpoint",
        "format": CHECKPOINT_FORMAT,
        "boot_cpu": config.execution.get("boot_cpu", "atomic"),
        "cores": cores,
        "width": 4,  # O3 cores are switched out while the checkpoint is created; width is irrelevant
        "params": {},
        "hardware": config.hardware,
        "command": COMMAND.format(benchmark=workload, cores=cores),
        "kernel": str(resources / KERNEL),
        "disk": str(resources / DISK),
        "root_partition": ROOT_PARTITION,
    }


def ensure_checkpoint(config: Config, workload: str, cores: int) -> str:
    """Create the ROI-start checkpoint if missing/stale; return its key. Safe across processes."""
    base = checkpoint_dir(config, workload, cores)
    base.mkdir(parents=True, exist_ok=True)
    spec = _checkpoint_spec(config, workload, cores)
    h = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    h.update((config.third_party / "gem5" / ".git" / "HEAD").read_bytes())
    key = h.hexdigest()
    with (base / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        stamp = base / "inputs.sha256"
        if stamp.exists() and stamp.read_text() == key and (base / "cpt" / "m5.cpt").exists():
            return key
        name = f"checkpoint/{workload}/c{cores}"
        attempts = 1 + config.execution["boot_retries"]
        for attempt in range(1, attempts + 1):
            for stale in ("cpt", "m5out"):
                shutil.rmtree(base / stale, ignore_errors=True)
            stamp.unlink(missing_ok=True)
            spec_file = base / "gem5-spec.json"
            spec_file.write_text(json.dumps({**spec, "checkpoint_dir": str(base / "cpt")}, indent=2))
            (base / "m5out").mkdir()
            log.info("%s: booting with %s CPU (attempt %d/%d)", name, spec["boot_cpu"], attempt, attempts)
            try:
                with guard.slot(config.out, name, host_limit(config)):
                    guard.preflight(config.out, name, Path(build.binary(config)), spec, ())
                    guard.ledger(config.out, "start", name, attempt=attempt)
                    usage = shell.run(
                        [build.binary(config), "-d", base / "m5out", GUEST_SCRIPT, spec_file],
                        log=base / "gem5.log",
                        timeout_s=config.execution.get("checkpoint_timeout_hours", 12) * 3600,
                        stalled=_boot_watchdog(base / "m5out", config.execution["boot_stall_minutes"] * 60),
                    )
            except shell.CommandStalled:
                guard.ledger(config.out, "fail", name, error="boot stalled", attempt=attempt)
                log.warning("%s: guest boot stalled (attempt %d/%d)", name, attempt, attempts)
                continue
            if not (base / "m5out" / "checkpoint_saved").exists() or not (base / "cpt" / "m5.cpt").exists():
                raise RuntimeError(f"{name}: gem5 exited without saving a checkpoint (see {base / 'gem5.log'})")
            (base / "host.json").write_text(json.dumps({**usage, "finished_at": time.strftime("%FT%T%z")}, indent=2))
            stamp.write_text(key)
            guard.ledger(config.out, "done", name, wall_s=usage["wall_s"])
            log.info("%s: saved in %.1f min (max RSS %.1f GiB)", name, usage["wall_s"] / 60, usage["max_rss_kb"] / 2**20)
            return key
        raise RuntimeError(f"{name}: guest boot stalled {attempts} times")


# --- measurement runs ---


def _guest_spec(config: Config, run: Run) -> dict:
    resources = config.third_party / "resources"
    return {
        "cores": run.cores,
        "width": run.width,
        "params": run.variant.params,
        "hardware": config.hardware,
        "command": COMMAND.format(benchmark=run.workload, cores=run.cores),
        "kernel": str(resources / KERNEL),
        "disk": str(resources / DISK),
        "root_partition": ROOT_PARTITION,
    }


def _cache_key(config: Config, run: Run, spec: dict, extra: bytes = b"") -> str:
    h = hashlib.sha256()
    h.update(json.dumps(spec, sort_keys=True).encode())
    h.update((config.third_party / "gem5" / ".git" / "HEAD").read_bytes())
    h.update(GUEST_SCRIPT.read_bytes())
    for patch in run.variant.patches:
        h.update(config.path(patch).read_bytes())
    h.update(extra)
    return h.hexdigest()


def _simulate_with_retries(config: Config, run: Run, spec: dict, outdir: Path) -> None:
    attempts = 1 + config.execution["boot_retries"]
    for attempt in range(1, attempts + 1):
        try:
            _simulate_once(config, run, spec, outdir)
            return
        except shell.CommandStalled:
            log.warning("%s: guest boot stalled (attempt %d/%d)", run.id, attempt, attempts)
    raise RuntimeError(f"{run.id}: guest boot stalled {attempts} times")


def _simulate_once(config: Config, run: Run, spec: dict, outdir: Path) -> None:
    spec_file = outdir.parent / "gem5-spec.json"
    outdir.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(json.dumps(spec, indent=2))
    for marker in ("roi_started", "roi_complete"):
        (outdir / marker).unlink(missing_ok=True)
    (outdir.parent / "host.json").unlink(missing_ok=True)

    log.info("%s: simulating", run.id)
    usage = shell.run(
        [build.binary(config, run.variant.patches), "-d", outdir, GUEST_SCRIPT, spec_file],
        log=outdir.parent / "gem5.log",
        timeout_s=config.execution["run_timeout_hours"] * 3600,
        stalled=_boot_watchdog(outdir, config.execution["boot_stall_minutes"] * 60),
    )
    if not (outdir / "roi_complete").exists():
        raise RuntimeError(f"{run.id}: gem5 exited before the ROI finished (see {outdir.parent / 'gem5.log'})")
    (outdir.parent / "host.json").write_text(json.dumps({**usage, "finished_at": time.strftime("%FT%T%z")}, indent=2))


def _boot_watchdog(outdir: Path, limit_s: float) -> Callable[[], bool]:
    console = outdir / "board.pc.com_1.device"
    started = time.time()

    def stalled() -> bool:
        if (outdir / "roi_started").exists():
            return False
        last_output = console.stat().st_mtime if console.exists() else started
        return time.time() - max(last_output, started) > limit_s

    return stalled
