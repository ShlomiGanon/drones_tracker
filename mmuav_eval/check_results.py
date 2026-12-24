"""Check track files before scoring.

  python -m mmuav_eval.check_results --out DIR [--fixed-list N] [--trackers a,b,c]
"""
import argparse
import math
import sys
from pathlib import Path

from .common import CAMERAS, LABEL_STEP, sequence_list
from .run import expected_length, track_file


def check_file(path, length, scored):
    if not path.exists():
        return ["missing"], []
    bad, seen, n = [], set(), 0
    for k, line in enumerate(path.read_text().split("\n")[:-1], 1):
        p = line.split(",")
        try:
            v = [float(x) for x in p]
        except ValueError:
            bad.append(f"line {k}: blank or not numeric")
            continue
        if len(v) < 9 or not all(map(math.isfinite, v)):
            bad.append(f"line {k}: needs at least 9 finite numbers")
            continue
        f, i, w, h = v[0], v[1], v[4], v[5]
        if f != int(f) or not 1 <= f <= length:
            bad.append(f"line {k}: frame {p[0]} outside 1 to {length}")
        if scored and f % LABEL_STEP != 1:
            bad.append(f"line {k}: frame {p[0]} is not a labelled frame")
        if (f, i) in seen:
            bad.append(f"line {k}: frame {p[0]} has ID {p[1]} twice")
        if w <= 0 or h <= 0:
            bad.append(f"line {k}: size {p[4]} x {p[5]}")
        seen.add((f, i))
        n += 1
    return bad, [] if n else ["no rows"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fixed-list", type=int, default=40)
    ap.add_argument("--trackers", default="mmasort,botsort,ocsort")
    a = ap.parse_args()
    files = errors = warnings = 0
    for t in a.trackers.split(","):
        for c in CAMERAS:
            for s in sequence_list()[:a.fixed_list]:
                for kind in ("tracks_full", "tracks_scored"):
                    bad, warn = check_file(track_file(a.out, t, c, s, kind), expected_length(s), kind == "tracks_scored")
                    files += 1
                    errors += len(bad)
                    warnings += len(warn)
                    for m in bad[:5]:
                        print(f"ERROR   {t} {c} {s} {kind}: {m}")
                    for m in warn:
                        print(f"warning {t} {c} {s} {kind}: {m}")
    print(f"{files} files, {errors} errors, {warnings} warnings")
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
