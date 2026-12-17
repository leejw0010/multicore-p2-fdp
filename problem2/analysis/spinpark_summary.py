"""Summarise spin-park stats of every finished run into a CSV.

Usage: python3 problem2/analysis/spinpark_summary.py [OUT_DIR] [CSV]
  OUT_DIR defaults to problem1/out, CSV to results/p2_spinpark.csv.
Reads <OUT_DIR>/runs/<variant>/<workload>/<cN_wM>/gem5/stats.txt (last dump),
sums the per-core spinPark counters, and adds simSeconds / simInsts and the
summed O3 numCycles. Runs without a finished stats.txt are skipped.
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COUNTERS = ["detections", "spinIterations", "spinOps", "parks", "parkAborts",
            "parkedCycles", "wakeSnoop", "wakeTimeout", "wakeOther",
            "creditedIterations", "patchedStores"]
LINE = re.compile(r"^(\S+)\s+(-?[\d.eE+-]+|nan|inf)\s")


def last_dump(path: Path) -> dict:
    blocks = path.read_text().split("---------- Begin Simulation Statistics ----------")
    stats = {}
    for line in blocks[-1].splitlines():
        m = LINE.match(line)
        if m:
            stats[m.group(1)] = float(m.group(2))
    return stats


def summarise(stats_txt: Path) -> dict:
    s = last_dump(stats_txt)
    row = defaultdict(float)
    for key, val in s.items():
        parts = key.rsplit(".", 2)
        if len(parts) == 3 and parts[1] == "spinPark" and parts[2] in COUNTERS:
            row[parts[2]] += val
        elif key.endswith(".core.numCycles") and "spinPark" not in key:
            row["numCycles_sum"] += val
    row["simSeconds"] = s.get("simSeconds", float("nan"))
    row["simInsts"] = s.get("simInsts", float("nan"))
    return row


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "problem1" / "out"
    dest = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "results" / "p2_spinpark.csv"
    rows = []
    for st in sorted(out.glob("runs/*/*/*/gem5/stats.txt")):
        run_dir = st.parent.parent
        if not (st.parent / "roi_complete").exists():
            continue
        variant, workload, cfg = run_dir.relative_to(out / "runs").parts
        rows.append({"variant": variant, "workload": workload, "config": cfg, **summarise(st)})
    fields = ["variant", "workload", "config", "simSeconds", "simInsts", "numCycles_sum", *COUNTERS]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore", restval=0)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} runs -> {dest}")


if __name__ == "__main__":
    main()
