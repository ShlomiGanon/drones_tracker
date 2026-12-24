"""Score the published tracks and compare with the values that are known to be right."""
import sys

from .common import CAMERAS, sequence_list, toolkit_dir
from .score import combine, evaluate, flat

# HOTA, MOTA, IDF1, ID switches: (rgb all, rgb 40, ir all, ir 40)
KNOWN = {
    "MMA-SORT (DefConv)": ((56.15, 63.26, 74.92, 159), (57.73, 66.26, 77.02, 55), (66.57, 79.48, 83.75, 131), (69.96, 81.03, 87.37, 30)),
    "MOTIP": ((53.04, 62.72, 65.06, 581), (54.11, 65.63, 65.70, 222), (59.67, 76.54, 70.23, 832), (62.89, 78.41, 74.54, 239)),
    "BoT-SORT": ((44.38, 60.88, 51.89, 988), (48.05, 64.44, 57.39, 316), (53.93, 78.18, 58.52, 968), (57.99, 79.21, 62.71, 277)),
    "OC-SORT": ((42.70, 59.51, 47.68, 1592), (46.19, 64.01, 52.39, 479), (52.97, 76.40, 55.82, 1453), (56.63, 77.92, 58.99, 402)),
}


def main():
    first = sequence_list()
    every = sorted(first + sequence_list("rest_seqs.txt"))
    parent = toolkit_dir() / "data" / "trackers" / "MMMUAV-for-plot"
    runs = {(t, c): (str(parent), t, f"track_results_{c}", c) for t in KNOWN for c in CAMERAS}
    res, bad = evaluate(runs, every, workers=8), 0
    for t, known in KNOWN.items():
        for k, (c, seqs) in enumerate((c, s) for c in CAMERAS for s in (every, first)):
            f = flat(combine(res[t, c], seqs))
            got = (round(f["HOTA"], 2), round(f["MOTA"], 2), round(f["IDF1"], 2), f["IDSW"])
            ok = all(abs(a - b) < 0.011 for a, b in zip(got, known[k]))
            bad += not ok
            print(f"{'ok  ' if ok else 'DIFF'} {t:20} {c:3} {len(seqs):3} sequences {got}" + ("" if ok else f" expected {known[k]}"))
    print("evaluator check:", "PASSED" if not bad else f"FAILED ({bad})")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
