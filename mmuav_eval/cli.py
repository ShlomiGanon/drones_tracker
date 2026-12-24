"""Command line of the comparison.

  python -m mmuav_eval.cli detect  --out DIR [--seqs LIST.txt | --fixed-list 40] [--workers N]
  python -m mmuav_eval.cli track   --out DIR --tracker mmasort|botsort|ocsort ...
  python -m mmuav_eval.cli progress --out DIR [--watch]
"""
import argparse
import json
import sys
import time
from pathlib import Path


def main():
    from .common import sequence_list
    from .run import run_stage

    ap = argparse.ArgumentParser(prog="python -m mmuav_eval.cli")
    ap.add_argument("action", choices=["detect", "track", "progress"])
    ap.add_argument("--out", type=Path, required=True, help="folder of this run")
    ap.add_argument("--tracker")
    ap.add_argument("--fixed-list", type=int, default=40, help="the first N sequences of the fixed list")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--watch", action="store_true")
    a = ap.parse_args()
    if a.action == "progress":
        while True:
            p = json.loads((a.out / "progress.json").read_text())
            left = "?" if p["seconds_left"] is None else f"{p['seconds_left'] / 60:.0f}"
            print(f"{p['stage']} {p['percent']}%, about {left} min left. {p['sequences_done']} of {p['sequences']} "
                  f"sequences, {len(p['failures'])} failures.", flush=True)
            if not a.watch:
                return 0
            time.sleep(10)
    names = sequence_list()[:a.fixed_list]
    ok = run_stage("detect" if a.action == "detect" else "track", a.out.resolve(), names, a.workers, slug=a.tracker)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
