"""Scores of several runs on the same sequences, and one set of tables for them.

The scores come from mmuav_eval.score, so from the authors' evaluation toolkit.
"""
import statistics

from .ablation import CAMERA, NAMES
from .ablation_six import change
from .common import CAMERAS, write_json
from .run import expected_length, track_file
from .score import FIELDS, combine, evaluate, flat
from .tables import text, write_csv

EXPLAIN = ("HOTA, DetA, AssA, MOTA and IDF1 are in percent, and higher is better. For ID switches, false alarms and misses, "
           "lower is better. In brackets: the change from the first row, calculated before rounding.")


def score_runs(where, names, workers=4):
    """where: {run: (parent folder, tracker folder)}. Returns (total, single), both with the keys (run, camera)."""
    missing = [f"{r} {c} {s}" for r, w in where.items() for c in CAMERAS for s in names if not track_file(*w, c, s, "tracks_scored").is_file()]
    if missing:
        raise SystemExit(f"STOP: {len(missing)} track files are missing, for example {missing[0]}. Nothing was scored.")
    jobs = {(r, c): (str(w[0]), w[1], f"tracks_scored/{c}", c) for r, w in where.items() for c in CAMERAS}
    raw = evaluate(jobs, names, workers=workers, chunk=5)
    return ({k: flat(combine(v, names)) for k, v in raw.items()}, {k: {s: flat(v[s]) for s in names} for k, v in raw.items()})


def compare_hota(single, run, first, camera, names):
    """In how many sequences HOTA is better, worse or the same as in the first run, and the median change."""
    d = [single[run, camera][s]["HOTA"] - single[first, camera][s]["HOTA"] for s in names]
    better, worse = sum(x > 1e-9 for x in d), sum(x < -1e-9 for x in d)
    return {"better": better, "worse": worse, "same": len(d) - better - worse, "median_change": statistics.median(d)}


def write_tables(folder, stem, title, notes, titles, total, single, names, label=""):
    """Writes STEM.md, STEM.csv, STEM_per_sequence.csv and STEM_scores.json. titles: {run: name}, the reference first."""
    first, *others = titles
    counts = {(r, c): compare_hota(single, r, first, c, names) for r in others for c in CAMERAS}
    md = [f"# {title}", "", *notes, "", EXPLAIN, ""]
    for c in CAMERAS:
        md += [f"## {CAMERA[c]}{label}", "", "| Run | " + " | ".join(NAMES.get(f, f) for f in FIELDS) + " |", "| --- |" + " ---: |" * len(FIELDS),
               f"| **{titles[first]}** | " + " | ".join(text(f, total[first, c][f]) for f in FIELDS) + " |"]
        for r in others:
            md.append(f"| {titles[r]} | " + " | ".join(f"{text(f, total[r, c][f])} ({change(f, total[r, c][f], total[first, c][f])})" for f in FIELDS) + " |")
        md += ["", "| HOTA in the single sequences | Better | Worse | The same | Median change |", "| --- | ---: | ---: | ---: | ---: |"]
        for r in others:
            k = counts[r, c]
            md.append(f"| {titles[r]} | {k['better']} | {k['worse']} | {k['same']} | {change('HOTA', k['median_change'], 0)} |")
        md.append("")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stem}.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    write_csv(folder / f"{stem}.csv", ["camera", "run", "sequences", *(x for f in FIELDS for x in (f, f"{f}_change"))],
              [[c, titles[r], len(names), *(x for f in FIELDS for x in (text(f, total[r, c][f]), "" if r == first else change(f, total[r, c][f], total[first, c][f])))]
               for c in CAMERAS for r in titles])
    write_csv(folder / f"{stem}_per_sequence.csv", ["camera", "sequence", "frames", "run", *FIELDS],
              [[c, s, expected_length(s), titles[r], *(text(f, single[r, c][s][f]) for f in FIELDS)] for c in CAMERAS for s in names for r in titles])
    write_json(folder / f"{stem}_scores.json", {
        "sequences": names, "total": {f"{r}_{c}": v for (r, c), v in total.items()},
        "better_worse_same": {f"{r}_{c}": v for (r, c), v in counts.items()}, "per_sequence": {f"{r}_{c}": v for (r, c), v in single.items()}})
    return "\n".join(md)
