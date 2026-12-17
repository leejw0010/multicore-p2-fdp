"""SE check of the stock FU-busy counter: same as se_spin.py, 4th arg = IntALU count.

usage: gem5.opt -d OUT se_spin.py BINARY NTHREADS '{"spinDetector": "counter", ...}'
Same core/cache parameters as the FS flow (problem1/configs/problem1.yaml).
"""
import json
import sys

import m5
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import (
    PrivateL1SharedL2CacheHierarchy,
)
from gem5.components.memory import DualChannelDDR4_2400
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator

binary, nthreads, params, alu = sys.argv[1], int(sys.argv[2]), json.loads(sys.argv[3]), int(sys.argv[4])

processor = SimpleProcessor(cpu_type=CPUTypes.O3, isa=ISA.X86, num_cores=nthreads)
for core in processor.get_cores():
    o3 = core.core
    for name in ("fetchWidth", "decodeWidth", "renameWidth", "dispatchWidth", "issueWidth", "commitWidth"):
        setattr(o3, name, 4)
    o3.cacheLoadPorts, o3.cacheStorePorts = 2, 1
    o3.instQueues[0].fuPool.FUList[0].count = alu  # IntALU units
    for k, v in params.items():
        setattr(o3, k, v)
board = SimpleBoard(
    clk_freq="3GHz",
    processor=processor,
    memory=DualChannelDDR4_2400(size="3GiB"),
    cache_hierarchy=PrivateL1SharedL2CacheHierarchy(
        l1d_size="32KiB", l1i_size="32KiB", l2_size=f"{512 * nthreads}KiB"
    ),
)
board.set_se_binary_workload(BinaryResource(local_path=binary), arguments=[str(nthreads)])
Simulator(board=board).run()
print("simTicks", m5.curTick())
