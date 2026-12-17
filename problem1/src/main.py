import argparse
import fnmatch
import logging
from pathlib import Path

import pipeline
import report
from core import config


def main() -> None:
    parser = argparse.ArgumentParser(description="gem5 -> McPAT -> HotSpot simulation flow")
    parser.add_argument("config", type=Path, help="experiment configuration (YAML)")
    parser.add_argument(
        "--only", action="append", default=[], metavar="RUN_ID",
        help="run only matching run ids (glob, e.g. 'baseline/streamcluster/*'); repeatable",
    )
    parser.add_argument("--list", action="store_true", help="print run ids (and cache state) and exit")
    parser.add_argument("--no-report", action="store_true", help="skip HTML/CSV report generation")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")

    cfg = config.load(args.config)
    runs = [r for r in cfg.runs if not args.only or any(fnmatch.fnmatch(r.id, p) for p in args.only)]
    if args.only and not runs:
        raise SystemExit(f"no run matches {args.only}")
    if args.list:
        for run in runs:
            state = "done" if pipeline.result_path(cfg, run).exists() else "todo"
            print(f"{state}\t{run.id}")
        return
    failed = pipeline.run_all(cfg, runs)
    if not args.no_report:
        page = report.write(cfg)
        logging.info("report: %s", page)
    if failed:
        raise SystemExit(f"{len(failed)} run(s) failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
