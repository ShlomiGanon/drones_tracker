"""RECONSTRUCTION. Scores of the full model, OGAA OFF and ADFM OFF, all from the lab computer.

This is not the script that made the results. The original (local commit 92f59e3 on the lab
computer) was not available when this file was written on 27 Dec 2026 from the description of
that run and its final tables.

  python score_lab.py partial       every sequence finished so far, labelled "partial"
  python score_lab.py final         all 121

Scores with mmuav_eval.score, so with the authors' own toolkit. Reads the tracks of the two runs in
WORK and of the full model in FULL, never those of the second computer, and stops if the saved
scores of the full model do not come out again. Writes to SAVED/outputs/lab_ablation_121.
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "experiments/mmuav_comparison/second_computer")]

from mmuav_eval.ablation import CAMERA  # noqa: E402
from mmuav_eval.ablation_network import LABEL, TRACK, finished  # noqa: E402
from mmuav_eval.ablation_six import SLUG, change  # noqa: E402
from mmuav_eval.common import CAMERAS, fixed_list, write_json  # noqa: E402
from mmuav_eval.run import expected_length  # noqa: E402
from mmuav_eval.score import FIELDS, combine, flat  # noqa: E402
from mmuav_eval.tables import text, write_csv  # noqa: E402
from score81 import OFF, VERSIONS, raw_scores, sign, sums, table  # noqa: E402

EXPLAIN = ("HOTA, DetA, AssA, MOTA and IDF1 in percent, higher is better. ID switches, false alarms and misses: lower is better. "
           "In brackets: the change from the full model.")


def same_as_saved(full, raw, total, names):
    """The saved scores of the full model must come out again."""
    known = json.loads((full / "comparison" / "all_scores.json").read_text(encoding="utf-8"))
    for c in CAMERAS:
        want = known[f"{SLUG}_{c}"]
        if any(want["per_sequence"][s] != flat(raw["FULL_MODEL", c][s]) for s in names) or (len(names) == 121 and want["total"] != total["FULL_MODEL", c]):
            raise SystemExit(f"STOP: scoring the full model again does not give the saved result ({c})")
    print("the saved scores of the full model are reproduced")


def hota_counts(single, names):
    out = {}
    for v in OFF:
        for c in CAMERAS:
            d = [single[v, c][s]["HOTA"] - single["FULL_MODEL", c][s]["HOTA"] for s in names]
            out[v, c] = {"better": sum(sign(x) > 0 for x in d), "worse": sum(sign(x) < 0 for x in d), "same": sum(sign(x) == 0 for x in d), "median": statistics.median(d)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["partial", "final"])
    ap.add_argument("--work", type=Path, default=Path("D:/mmuav_work/ablation_work"), help="tracks of the two runs")
    ap.add_argument("--full", type=Path, default=Path("D:/mmuav_work/outputs/20261224-1715_compare_121"), help="the finished run with the full model")
    ap.add_argument("--saved", type=Path, default=Path("F:/saved"))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    out, every = a.out or a.saved / "outputs" / "lab_ablation_121", fixed_list(121)
    names, final = [s for s in every if finished(a.work, s)], a.what == "final"
    n = len(names)
    if final and not n == len(set(names)) == 121:
        raise SystemExit(f"STOP: {n} of 121 sequences are finished. Nothing was scored.")
    if not n:
        raise SystemExit("STOP: no sequence is finished")

    where = {"FULL_MODEL": (a.full, SLUG), **{v: (a.work / v, TRACK) for v in OFF}}
    raw = raw_scores(where, VERSIONS, names, a.workers)
    total = {k: flat(combine(r, names)) for k, r in raw.items()}
    single = {k: {s: flat(r[s]) for s in names} for k, r in raw.items()}
    same_as_saved(a.full, raw, total, names)
    counts = hota_counts(single, names)

    label = "" if final else f" (partial, {n} of 121)"
    md = [f"# MMA-SORT with OGAA OFF and with ADFM OFF: {'all 121 test sequences' if final else f'PARTIAL, {n} of 121 sequences'}", "",
          f"Written {time.strftime('%d %b %Y %H:%M')}. Our own run.", "",
          f"- **OGAA and ADFM are {LABEL}.** The weights were trained with both parts ON. The change may therefore be larger than the real contribution of the part.",
          "- **All results come from the lab computer,** in all three versions. Nothing of the second computer is in these tables.",
          "- The full model is the saved full model of this computer. Its saved scores were calculated again first and came out equal.", "", EXPLAIN, ""]
    for c in CAMERAS:
        md += [f"## {CAMERA[c]}{label}", "", *table(total, c), ""]
    md += [f"## HOTA in the single sequences, against the full model{label}", "", "| Run | Camera | Better | Worse | Same | Median change |", "| --- | --- | ---: | ---: | ---: | ---: |"]
    for (v, c), k in counts.items():
        md.append(f"| {VERSIONS[v]} | {CAMERA[c]} | {k['better']} | {k['worse']} | {k['same']} | {change('HOTA', k['median'], 0)} |")
    md += ["", "\"Same\" means exactly equal. No statistical test was made.", ""]

    out.mkdir(parents=True, exist_ok=True)
    (out / ("ABLATION_OGAA_ADFM.md" if final else f"partial_{n:03d}_of_121.md")).write_text("\n".join(md), encoding="utf-8", newline="\n")
    if final:
        write_csv(out / "ABLATION_OGAA_ADFM.csv", ["camera", "run", "note", "sequences", *(x for f in FIELDS for x in (f, f"{f}_change")), "HOTA_better", "HOTA_worse", "HOTA_same", "HOTA_median_change"],
                  [[c, VERSIONS[v], LABEL if v in OFF else "every system ON", n,
                    *(x for f in FIELDS for x in (text(f, total[v, c][f]), change(f, total[v, c][f], total["FULL_MODEL", c][f]) if v in OFF else "")),
                    *([counts[v, c][k] for k in ("better", "worse", "same")] + [change("HOTA", counts[v, c]["median"], 0)] if v in OFF else [""] * 4)]
                   for c in CAMERAS for v in VERSIONS])
        write_csv(out / "per_sequence.csv", ["camera", "sequence", "run", "frames", *FIELDS, "HOTA_change"],
                  [[c, s, VERSIONS[v], expected_length(s), *(text(f, single[v, c][s][f]) for f in FIELDS),
                    change("HOTA", single[v, c][s]["HOTA"], single["FULL_MODEL", c][s]["HOTA"]) if v in OFF else ""] for c in CAMERAS for v in VERSIONS for s in names])
        write_json(out / "all_scores.json", {"total": {f"{v}_{c}": x for (v, c), x in total.items()}, "HOTA_counts": {f"{v}_{c}": x for (v, c), x in counts.items()},
                                             "per_sequence": {f"{v}_{c}": x for (v, c), x in single.items()}})
    sums(out)
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
