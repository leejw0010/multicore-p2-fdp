"""SE harness for the issue-queue models (problem2/test/iqtest).

usage: gem5.opt -d OUT se_iq.py BINARY SCALE '{"iqScheme": "ballerino", ...}'
Single O3 core with the same core/cache parameters as the FS flow
(problem1/configs/problem1.yaml, width 4). The JSON object is applied to the
core as flat parameters, like o3_params in configs/problem2.yaml.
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

binary, scale, params = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])

processor = SimpleProcessor(cpu_type=CPUTypes.O3, isa=ISA.X86, num_cores=1)
for core in processor.get_cores():
    o3 = core.core
    for name in ("fetchWidth", "decodeWidth", "renameWidth", "dispatchWidth", "issueWidth", "commitWidth"):
        setattr(o3, name, 4)
    o3.cacheLoadPorts, o3.cacheStorePorts = 2, 1
    for k, v in params.items():
        setattr(o3, k, v)
board = SimpleBoard(
    clk_freq="3GHz",
    processor=processor,
    memory=DualChannelDDR4_2400(size="3GiB"),
    cache_hierarchy=PrivateL1SharedL2CacheHierarchy(l1d_size="32KiB", l1i_size="32KiB", l2_size="512KiB"),
)
board.set_se_binary_workload(BinaryResource(local_path=binary), arguments=scale.split())
Simulator(board=board).run()
print("simTicks", m5.curTick())
