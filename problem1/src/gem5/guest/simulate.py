import json
import sys
from pathlib import Path

import m5
from gem5.components.boards.x86_board import X86Board
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import (
    PrivateL1SharedL2CacheHierarchy,
)
from gem5.components.memory import DualChannelDDR4_2400
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_switchable_processor import SimpleSwitchableProcessor
from gem5.isas import ISA
from gem5.resources.resource import DiskImageResource, KernelResource
from gem5.simulate.exit_event import ExitEvent
from gem5.simulate.simulator import Simulator

WIDTH_PARAMS = ("fetchWidth", "decodeWidth", "renameWidth", "dispatchWidth", "issueWidth", "commitWidth")


def configure_o3(core, spec: dict) -> None:
    for name in WIDTH_PARAMS:
        setattr(core, name, spec["width"])
    core.cacheLoadPorts = spec["hardware"]["cache_load_ports"]
    core.cacheStorePorts = spec["hardware"]["cache_store_ports"]
    for name, value in spec["params"].items():
        setattr(core, name, value)


def board_parts(spec: dict) -> dict:
    hardware = spec["hardware"]
    return {
        "clk_freq": f"{hardware['clock_ghz']}GHz",
        "memory": DualChannelDDR4_2400(size=hardware["memory_size"]),
        "cache_hierarchy": PrivateL1SharedL2CacheHierarchy(
            l1d_size=f"{hardware['l1d_size_kb']}KiB",
            l1i_size=f"{hardware['l1i_size_kb']}KiB",
            l2_size=f"{hardware['l2_size_kb_per_core'] * spec['cores']}KiB",
        ),
    }


def run_full_system(spec: dict) -> None:
    processor = SimpleSwitchableProcessor(
        starting_core_type=CPUTypes.KVM,
        switch_core_type=CPUTypes.O3,
        isa=ISA.X86,
        num_cores=spec["cores"],
    )
    for core in processor._switchable_cores["start"]:
        core.core.usePerf = False
    for core in processor._switchable_cores["switch"]:
        configure_o3(core.core, spec)
    board = X86Board(processor=processor, **board_parts(spec))
    board.set_kernel_disk_workload(
        kernel=KernelResource(local_path=spec["kernel"]),
        disk_image=DiskImageResource(local_path=spec["disk"], root_partition=spec["root_partition"]),
        readfile_contents=spec["command"],
    )

    def roi_begin():
        open(f"{m5.options.outdir}/roi_started", "w").close()
        m5.stats.reset()
        processor.switch()
        yield False

    def roi_end():
        m5.stats.dump()
        open(f"{m5.options.outdir}/roi_complete", "w").close()
        yield True

    Simulator(board=board, on_exit_event={ExitEvent.WORKBEGIN: roi_begin(), ExitEvent.WORKEND: roi_end()}).run()


# --- Checkpoint flow (added for hosts without /dev/kvm) ---
#
# "checkpoint": boot with `boot_cpu` (atomic or kvm) and save a checkpoint at the
#               ROI start (m5 workbegin), then exit. m5.checkpoint() drains and
#               writes dirty cache lines back to memory before serializing.
# "restore":    restore that checkpoint directly into O3 cores and measure the ROI.
#               Caches and predictors start cold, as in the original KVM->O3 switch.
#
# Both modes use SimpleSwitchableProcessor so the checkpoint and the restored system
# have identical SimObject paths. At checkpoint time the active cores are
# processor.start* (boot CPU); at restore time processor.start* are the O3 cores.

BOOT_CPUS = {"atomic": CPUTypes.ATOMIC, "kvm": CPUTypes.KVM}


def _board(processor, spec: dict, checkpoint: str | None = None) -> X86Board:
    board = X86Board(processor=processor, **board_parts(spec))
    board.set_kernel_disk_workload(
        kernel=KernelResource(local_path=spec["kernel"]),
        disk_image=DiskImageResource(local_path=spec["disk"], root_partition=spec["root_partition"]),
        readfile_contents=spec["command"],
        checkpoint=Path(checkpoint) if checkpoint else None,
    )
    return board


def make_checkpoint(spec: dict) -> None:
    boot = BOOT_CPUS[spec["boot_cpu"]]
    processor = SimpleSwitchableProcessor(
        starting_core_type=boot, switch_core_type=CPUTypes.O3, isa=ISA.X86, num_cores=spec["cores"]
    )
    if boot == CPUTypes.KVM:
        for core in processor._switchable_cores["start"]:
            core.core.usePerf = False
    board = _board(processor, spec)

    def roi_begin():
        open(f"{m5.options.outdir}/roi_started", "w").close()
        simulator.save_checkpoint(Path(spec["checkpoint_dir"]))
        open(f"{m5.options.outdir}/checkpoint_saved", "w").close()
        yield True

    def unexpected_end():
        raise RuntimeError("workend reached before workbegin while creating a checkpoint")
        yield True

    simulator = Simulator(
        board=board, on_exit_event={ExitEvent.WORKBEGIN: roi_begin(), ExitEvent.WORKEND: unexpected_end()}
    )
    simulator.run()


def restore_and_measure(spec: dict) -> None:
    processor = SimpleSwitchableProcessor(
        starting_core_type=CPUTypes.O3, switch_core_type=CPUTypes.ATOMIC, isa=ISA.X86, num_cores=spec["cores"]
    )
    for core in processor._switchable_cores["start"]:
        configure_o3(core.core, spec)
    board = _board(processor, spec, checkpoint=spec["checkpoint_dir"])

    def roi_begin():
        raise RuntimeError("unexpected second workbegin after restoring at the ROI start")
        yield False

    def roi_end():
        m5.stats.dump()
        open(f"{m5.options.outdir}/roi_complete", "w").close()
        yield True

    simulator = Simulator(
        board=board, on_exit_event={ExitEvent.WORKBEGIN: roi_begin(), ExitEvent.WORKEND: roi_end()}
    )
    # Instantiate (restores the checkpoint), then zero the stats so the dump covers
    # exactly checkpoint tick -> workend (simSeconds is measured from the last reset).
    simulator._instantiate()
    m5.stats.reset()
    open(f"{m5.options.outdir}/roi_started", "w").close()
    simulator.run()


def main(spec_path: str) -> None:
    with open(spec_path) as f:
        spec = json.load(f)
    mode = spec.get("mode", "full")
    if mode == "full":
        run_full_system(spec)
    elif mode == "checkpoint":
        make_checkpoint(spec)
    elif mode == "restore":
        restore_and_measure(spec)
    else:
        raise ValueError(f"unknown mode {mode!r}")


if __name__ == "__m5_main__":
    main(sys.argv[1])
