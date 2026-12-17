#!/usr/bin/env python3
"""P2-only McPAT/HotSpot replay from saved gem5 stats, with prefetch accounting options.

Does not modify problem1 code or the original result.json. It wraps problem1/src/mcpat/inputs.py
stat mapping in this process only and writes to <run_dir>/p2_power/<mode>/.

Modes
  none       : stock mapping (must reproduce the original result.json; sanity check)
  fill       : + accepted hardware-prefetch fills charged as cache write accesses
               (L1D and L2: HardPFReq.mshrMisses::total, i.e. prefetches that allocated an MSHR)
  fill_probe : fill + every prefetch candidate charged as a tag/read probe (prefetcher.pfIssued); upper bound

DRAM device energy (gem5 per-rank DRAMPower stats) is added to the summary as a separate, off-die term;
it is not fed to HotSpot.

Run inside the simulator container (McPAT binary is 32-bit):
  ../problem2/scripts/in_container.sh "python3 ../problem2/scripts/p2_power_replay.py --mode fill l2_srch/freqmine/c4_w4 ..."
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "problem1" / "src"))

from core import config as cfgmod  # noqa: E402
from gem5.result import Gem5Result  # noqa: E402
from hotspot import electrothermal  # noqa: E402
from hotspot.hotspot import HotSpot  # noqa: E402
from mcpat import inputs  # noqa: E402
from mcpat.model import McPATPowerModel  # noqa: E402
import pipeline  # noqa: E402

L2 = inputs.L2
RANK = r"board\.memory\.mem_ctrl\d*\.dram\.rank\d+\."
_orig_system, _orig_core = inputs._system_stats, inputs._core_stats
MODE = "none"


def _system_stats(sim):
    out = _orig_system(sim)
    if MODE != "none":
        g = out["system.L20"]
        g["write_accesses"] += sim.stat(f"{L2}.HardPFReq.mshrMisses::total", 0.0)
        if MODE == "fill_probe":
            g["read_accesses"] += sim.stat(f"{L2}.prefetcher.pfIssued", 0.0)
    return out


def _core_stats(sim, i):
    out = _orig_core(sim, i)
    if MODE != "none":
        l1d = sim.l1d_prefix(i)
        g = out[f"system.core{i}.dcache"]
        g["write_accesses"] += sim.stat(f"{l1d}.HardPFReq.mshrMisses::total", 0.0)
        if MODE == "fill_probe":
            g["read_accesses"] += sim.stat(f"{l1d}.prefetcher.pfIssued", 0.0)
    return out


inputs._system_stats, inputs._core_stats = _system_stats, _core_stats


def dram(sim):
    e = {k: sim.stat_sum(RANK + k) / 1e12 for k in
         ["actEnergy", "preEnergy", "readEnergy", "writeEnergy", "refreshEnergy", "actBackEnergy", "preBackEnergy", "totalEnergy"]}
    s = sim.stat("simSeconds")
    dyn = e["actEnergy"] + e["preEnergy"] + e["readEnergy"] + e["writeEnergy"]
    return {"dram_energy_j": e["totalEnergy"], "dram_power_w": e["totalEnergy"] / s,
            "dram_dynamic_energy_j": dyn, "dram_background_energy_j": e["totalEnergy"] - dyn}


def replay(conf, run, mode):
    global MODE
    MODE = mode
    run_dir = conf.run_dir(run)
    sim = Gem5Result.load(run_dir / "gem5", run.cores, conf.hardware["clock_ghz"])
    work = run_dir / "p2_power" / mode
    pm = McPATPowerModel(binary=conf.third_party / "mcpat" / "mcpat", template=conf.path(conf.mcpat["xml_template"]),
                         sim=sim, tech_nm=conf.mcpat["technology_nm"], workdir=work / "mcpat")
    tm = HotSpot(binary=conf.third_party / "hotspot" / "hotspot", config=conf.path(conf.hotspot["package_config"]),
                 grid=conf.hotspot["grid_size"], workdir=work / "hotspot")
    sol = electrothermal.solve(pm, tm, conf.electrothermal["tolerance_c"], conf.electrothermal["max_iterations"])
    res = pipeline._summarize(run, sim.performance, sol, pm.l1_caches(sol.temps_c), tm)
    res.update(dram(sim))
    res["system_energy_j"] = res["energy_j"] + res["dram_energy_j"]
    res["system_edp_js"] = res["system_energy_j"] * res["sim_seconds"]
    res["p2_power_mode"] = mode
    (work / "result.json").write_text(json.dumps(res, indent=2))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "problem1" / "configs" / "problem2.yaml"))
    ap.add_argument("--mode", choices=["none", "fill", "fill_probe"], default="fill")
    ap.add_argument("runs", nargs="+", help="variant/workload/cN_wM")
    a = ap.parse_args()
    conf = cfgmod.load(Path(a.config))
    by_id = {r.id: r for r in conf.runs}
    for rid in a.runs:
        r = replay(conf, by_id[rid], a.mode)
        print(f"{rid} {a.mode} chip {r['power_total_w']:.4f} W L1 {r['power_l1_w']:.4f} L2 {r['power_l2_w']:.4f} "
              f"energy {r['energy_j']:.4f} J dram {r['dram_power_w']:.3f} W sys_energy {r['system_energy_j']:.4f} J "
              f"peak {r['temp_peak_c']:.2f} C", flush=True)


if __name__ == "__main__":
    main()
