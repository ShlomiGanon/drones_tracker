"""Score every tracker of a run and write the tables.

  python -m mmuav_eval.tables --out DIR [--fixed-list N]
"""
import argparse
import csv
import sys
from pathlib import Path

from .common import CAMERAS, sequence_list, write_json
from .run import competitors, expected_length, track_file
from .score import FIELDS, combine, evaluate, flat


def trackers():
    """slug -> (name, role)"""
    out = {"mmasort": ("MMA-SORT", "main")}
    out.update({e["slug"]: (e["short_name"], e["role"]) for e in competitors().values()})
    return out


def text(field, v):
    return str(v) if field in ("IDSW", "FP", "FN") else f"{v:.2f}"


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fixed-list", type=int, default=40)
    a = ap.parse_args()
    a.out = a.out.resolve()
    names, tr = sequence_list()[:a.fixed_list], trackers()
    missing = [(t, c, s) for t in tr for c in CAMERAS for s in names if not track_file(a.out, t, c, s, "tracks_scored").exists()]
    if missing:
        sys.exit(f"STOP: {len(missing)} track files are missing, for example {missing[0]}. Nothing was scored.")
    runs = {(t, c): (str(a.out), t, f"tracks_scored/{c}", c) for t in tr for c in CAMERAS}
    raw = evaluate(runs, names, workers=12, chunk=5)
    total = {k: flat(combine(raw[k], names)) for k in runs}
    single = {k: {s: flat(raw[k][s]) for s in names} for k in runs}

    for t in tr:
        folder = a.out / t / "metrics"
        write_csv(folder / "summary.csv", ["camera", "sequences", *FIELDS],
                  [[c, len(names), *(text(f, total[t, c][f]) for f in FIELDS)] for c in CAMERAS])
        write_csv(folder / "per_sequence.csv", ["camera", "sequence", "frames", *FIELDS],
                  [[c, s, expected_length(s), *(text(f, single[t, c][s][f]) for f in FIELDS)] for c in CAMERAS for s in names])

    comp = a.out / "comparison"
    write_csv(comp / "comparison.csv", ["camera", "tracker", "role", "sequences", *FIELDS],
              [[c, tr[t][0], tr[t][1], len(names), *(text(f, total[t, c][f]) for f in FIELDS)] for c in CAMERAS for t in tr])
    md = [f"# Our own run, {len(names)} sequences", "", "All trackers read the same saved detections. HOTA to IDF1 in percent.", ""]
    for c in CAMERAS:
        md += [f"## {c.upper()} tracks on {c.upper()} labels, {len(names)} sequences", "",
               "| Tracker | HOTA | DetA | AssA | MOTA | IDF1 | ID switches | False alarms | Misses |",
               "| --- " * 9 + "|"]
        for role in ("main", "sensitivity"):
            for t in tr:
                if tr[t][1] == role:
                    label = tr[t][0] + (" (extra row, not the main result)" if role != "main" else "")
                    md.append(f"| {label} | " + " | ".join(text(f, total[t, c][f]) for f in FIELDS) + " |")
        md.append("")
        for t in tr:
            if t != "mmasort":
                m, o = single["mmasort", c], single[t, c]
                win = sum(m[s]["HOTA"] > o[s]["HOTA"] + 1e-9 for s in names)
                lose = sum(m[s]["HOTA"] < o[s]["HOTA"] - 1e-9 for s in names)
                md.append(f"- MMA-SORT has the higher HOTA than {tr[t][0]} on **{win} of {len(names)}** sequences, "
                          f"the lower on {lose}, equal on {len(names) - win - lose}.")
        md.append("")
    (comp / "comparison.md").write_text("\n".join(md), encoding="utf-8")
    write_json(comp / "all_scores.json", {f"{t}_{c}": {"total": total[t, c], "per_sequence": single[t, c]} for t, c in runs})
    print("\n".join(md))


if __name__ == "__main__":
    main()
