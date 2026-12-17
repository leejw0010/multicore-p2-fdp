# Builds (does not simulate) the stdlib hierarchy for each prefetcher spec and prints what was attached.
import sys
import m5
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import PrivateL1SharedL2CacheHierarchy
from gem5.components.memory import SingleChannelDDR4_2400
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA

spec = sys.argv[1] if len(sys.argv) > 1 else ""
proc = SimpleProcessor(cpu_type=CPUTypes.O3, isa=ISA.X86, num_cores=2)
for c in proc.get_cores():
    c.core.p2L1DPf = spec
    c.core.p2L2Pf = spec
board = SimpleBoard(clk_freq="3GHz", processor=proc, memory=SingleChannelDDR4_2400("1GiB"),
                    cache_hierarchy=PrivateL1SharedL2CacheHierarchy(l1d_size="32KiB", l1i_size="32KiB", l2_size="1MiB"))
board._connect_things() if hasattr(board, "_connect_things") else None
h = board.get_cache_hierarchy()
def d(c):
    p = c.prefetcher
    return "NULL" if not hasattr(p, "type") else type(p).__name__ + " " + str({k: str(v) for k, v in p._values.items() if k in ("degree", "distance")})
print("SPEC", repr(spec), "| L1D:", d(h.l1dcaches[0]), d(h.l1dcaches[1]), "| L2:", d(h.l2cache), "| L1I:", d(h.l1icaches[0]))
