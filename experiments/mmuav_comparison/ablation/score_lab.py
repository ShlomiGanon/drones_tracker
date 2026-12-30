"""Scores of the full model, OGAA OFF and ADFM OFF on the same sequences.

  python score_lab.py --work DIR --full RUN --out DIR                 every finished sequence
  python score_lab.py --work DIR --full RUN --out DIR --seqs 121      exactly these; stops if one is missing

--work  the folder of run_lab_rest.py, with OGAA_OFF and ADFM_OFF
--full  a finished run of the comparison, with the tracks of the full model in "mmasort"
Scoring is that of mmuav_eval.score, so the authors' evaluation toolkit. If RUN already holds scores of
the full model, they are calculated again and must come out equal. RUN and --work are only read.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mmuav_eval.ablation_network import LABEL, RUNS, TRACK, WARNING, finished  # noqa: E402
from mmuav_eval.common import CAMERAS, OUTPUTS, fixed_list  # noqa: E402
from mmuav_eval.run import track_file  # noqa: E402
from mmuav_eval.scoreboard import score_runs, write_tables  # noqa: E402

FULL = "mmasort"


def known_scores(full):
    """{(camera, sequence): scores} of the full model that were saved with the run, if there are any."""
    for path in (full / "comparison" / "all_scores.json", full / "COMPARISON_scores.json"):
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            per = {c: data["per_sequence"][f"{FULL}_{c}"] if "per_sequence" in data else data[f"{FULL}_{c}"]["per_sequence"] for c in CAMERAS}
            return {(c, s): v for c in CAMERAS for s, v in per[c].items()}
    return {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--work", type=Path, default=OUTPUTS / "lab_rest")
    ap.add_argument("--full", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seqs", default="", help="numbers with commas, or 40, or 121")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    a.work, a.full, a.out = a.work.resolve(), a.full.resolve(), a.out.resolve()
    if a.seqs:
        names = fixed_list(int(a.seqs)) if a.seqs in ("40", "121") else a.seqs.split(",")
        missing = [s for s in names if not finished(a.work, s)]
        if missing:
            raise SystemExit(f"STOP: {len(missing)} of {len(names)} sequences are not finished, for example {missing[0]}. Nothing was scored.")
    else:
        names = [s for s in fixed_list(121) if finished(a.work, s) and all(track_file(a.full, FULL, c, s, "tracks_scored").is_file() for c in CAMERAS)]
        if not names:
            raise SystemExit("STOP: no sequence is finished in all three versions")

    titles = {"full": "Full model", **{r: f"{v[2]} OFF" for r, v in RUNS.items()}}
    where = {"full": (a.full, FULL), **{r: (a.work / r, TRACK) for r in RUNS}}
    total, single = score_runs(where, names, a.workers)
    known = known_scores(a.full)
    checked = [(c, s) for c in CAMERAS for s in names if (c, s) in known]
    different = [f"{c} {s}" for c, s in checked if known[c, s] != single["full", c][s]]
    if different:
        raise SystemExit(f"STOP: the saved scores of the full model do not come out again: {', '.join(different[:5])}")

    final = len(names) == 121
    print(write_tables(a.out, "lab_ablation_121" if final else f"partial_{len(names):03d}_of_121",
                       "MMA-SORT with OGAA OFF and with ADFM OFF, " + ("all 121 test sequences" if final else f"PARTIAL: {len(names)} of 121 test sequences"),
                       [f"**OGAA and ADFM are {LABEL}.** {WARNING}", "",
                        f"The saved scores of the full model were calculated again and are equal in {len(checked)} of {2 * len(names)} cases that could be compared."
                        if checked else "There were no saved scores of the full model to compare with."],
                       titles, total, single, names, "" if final else f" (partial, {len(names)} of 121)"))
    print(f"\nSaved in {a.out}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
