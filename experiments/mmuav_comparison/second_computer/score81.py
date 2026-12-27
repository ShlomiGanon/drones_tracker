"""Scores of the full model, OGAA OFF and ADFM OFF: 40 sequences of the first computer, 81 of the second.

  python score81.py partial        the 40 and the sequences finished so far, labelled "partial"
  python score81.py final          all 121, the 81 and the 40 alone, and the effect of the computer
  python score81.py show           prints the final tables again

Reads only SAVED (default F:/saved) and the evaluation toolkit, with the scoring of mmuav_eval.score.
Writes to SAVED/outputs/second_computer_ablation. Stops if the old scores are not reproduced.
"""
import argparse
import csv
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mmuav_eval.ablation import CAMERA, NAMES  # noqa: E402
from mmuav_eval.ablation_six import change  # noqa: E402
from mmuav_eval.common import CAMERAS, sequence_list, write_json  # noqa: E402
from mmuav_eval.run import expected_length, track_file  # noqa: E402
from mmuav_eval.score import FIELDS, combine, evaluate, flat  # noqa: E402
from mmuav_eval.tables import text, write_csv  # noqa: E402

VERSIONS = {"FULL_MODEL": "Full model", "OGAA_OFF": "OGAA OFF", "ADFM_OFF": "ADFM OFF"}
OFF = ("OGAA_OFF", "ADFM_OFF")
LABEL = "switched off at inference, not retrained"
COLS = [NAMES.get(f, f) for f in FIELDS]
HEAD = "| Run | " + " | ".join(COLS) + " |\n| --- |" + " ---: |" * len(COLS)


def places(saved):
    old = {"FULL_MODEL": (saved / "outputs/20261224-1715_compare_121", "mmasort"),
           "OGAA_OFF": (saved / "ablation_work/OGAA_OFF", "tracker"), "ADFM_OFF": (saved / "ablation_work/ADFM_OFF", "tracker")}
    return old, {v: (saved / "ablation_work/second_computer_81" / v, "tracker") for v in VERSIONS}


def finished(saved):
    return json.loads((saved / "ablation_work/second_computer_81/progress.json").read_text())


def raw_scores(where, versions, seqs, workers):
    """{(version, camera): {sequence: raw result}}; every sequence must have its track file."""
    for v in versions:
        for c in CAMERAS:
            for s in seqs:
                if not track_file(*where[v], c, s, "tracks_scored").is_file():
                    raise SystemExit(f"STOP: no tracks of {v} {c} {s}. Nothing was scored.")
    jobs = {(v, c): (str(where[v][0]), where[v][1], f"tracks_scored/{c}", c) for v in versions for c in CAMERAS}
    return evaluate(jobs, seqs, workers=workers, chunk=5)


def totals(raw, seqs):
    """Per camera, and both cameras scored together as one benchmark (all colour, then all thermal sequences)."""
    out = {(v, c): flat(combine(raw[v, c], seqs)) for v, c in raw}
    for v in {v for v, _ in raw}:
        both = {f"{c}_{s}": raw[v, c][s] for c in CAMERAS for s in seqs}
        out[v, "both"] = flat(combine(both, list(both)))
    return out


def table(t, c):
    rows = [HEAD, "| **Full model** | " + " | ".join(text(f, t["FULL_MODEL", c][f]) for f in FIELDS) + " |"]
    for v in OFF:
        rows.append(f"| {VERSIONS[v]} | " + " | ".join(f"{text(f, t[v, c][f])} ({change(f, t[v, c][f], t['FULL_MODEL', c][f])})" for f in FIELDS) + " |")
    return rows


def sign(x):
    return 0 if abs(x) < 1e-9 else (1 if x > 0 else -1)


def old_scores_again(saved, raw_old, raw_full_81, first, done):
    """The saved scores of the first computer must come out again."""
    known = json.loads((saved / "outputs/20261224-1715_compare_121/comparison/all_scores.json").read_text())
    for c in CAMERAS:
        for raw, seqs in ((raw_old["FULL_MODEL", c], first), (raw_full_81["FULL_MODEL", c], done)):
            if any(flat(raw[s]) != known[f"mmasort_{c}"]["per_sequence"][s] for s in seqs):
                raise SystemExit(f"STOP: the old scores of the full model are not reproduced ({c})")
        if len(done) == 81:
            every = first + done
            if flat(combine({**raw_old["FULL_MODEL", c], **raw_full_81["FULL_MODEL", c]}, every)) != known[f"mmasort_{c}"]["total"]:
                raise SystemExit(f"STOP: the old total of the full model is not reproduced ({c})")
    for v in OFF:
        with open(saved / f"outputs/20261224-2038_ablation_121/{v}/per_sequence.csv", newline="") as f:
            rows = {(r["camera"], r["sequence"]): r for r in csv.DictReader(f)}
        for c in CAMERAS:
            for s in first:
                x = flat(raw_old[v, c][s])
                if any(text(f, x[f]) != rows[c, s][f] for f in FIELDS):
                    raise SystemExit(f"STOP: the old score of {v} {c} {s} is not reproduced")
    print("the saved scores of the first computer are reproduced")


def sums(folder):
    rows = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  ./{p.relative_to(folder).as_posix()}\n" for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "SHA256SUMS.txt"]
    (folder / "SHA256SUMS.txt").write_text("".join(rows), encoding="ascii", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["partial", "final", "show"])
    ap.add_argument("--saved", type=Path, default=Path("F:/saved"))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    out = a.out or a.saved / "outputs" / "second_computer_ablation"
    if a.what == "show":
        sys.stdout.reconfigure(encoding="utf-8")
        print((out / "ABLATION_OGAA_ADFM.md").read_text(encoding="utf-8"))
        return 0
    progress = finished(a.saved)
    first, rest = sequence_list(), sequence_list("rest_seqs.txt")
    done = [s for s in rest if s in progress["done"]]
    if a.what == "final" and not (len(first) == 40 and done == rest and len(set(first + done)) == 121):
        raise SystemExit(f"STOP: {len(first)} old and {len(done)} new sequences, not 40 and 81. Nothing was scored.")
    old, new = places(a.saved)
    raw_old = raw_scores(old, VERSIONS, first, a.workers)
    raw_new = raw_scores(new, VERSIONS, done, a.workers)
    raw_full = raw_scores(old, ["FULL_MODEL"], done, a.workers)         # the first computer on the same sequences
    old_scores_again(a.saved, raw_old, raw_full, first, done)

    every = first + done
    mix = {k: {**raw_old[k], **raw_new[k]} for k in raw_old}
    for k, r in mix.items():
        if len(r) != len(every):
            raise SystemExit(f"STOP: {k} has {len(r)} sequences")
    t_all, t_new, t_old, t_first_pc = totals(mix, every), totals(raw_new, done), totals(raw_old, first), totals(raw_full, done)
    single = {k: {s: flat(r[s]) for s in every} for k, r in mix.items()}
    out.mkdir(parents=True, exist_ok=True)
    n, stamp = len(done), time.strftime("%d %b %Y %H:%M")
    explain = "HOTA, DetA, AssA, MOTA and IDF1 in percent, higher is better. ID switches, false alarms and misses: lower is better. In brackets: the change from the full model in the same table."

    if a.what == "partial":
        md = [f"# PARTIAL scores: {40 + n} of 121 sequences", "", f"**PARTIAL: 40 sequences of the first computer and {n} of the 81 of the second.** {stamp}. OGAA and ADFM are {LABEL}.", explain, ""]
        for c in CAMERAS:
            md += [f"## {CAMERA[c]} (partial, {40 + n} of 121)", "", *table(t_all, c), ""]
        (out / f"partial_{n}.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
        print("\n".join(md))
        return 0

    pc = {c: {f: t_new["FULL_MODEL", c][f] - t_first_pc["FULL_MODEL", c][f] for f in FIELDS} for c in CAMERAS}
    md = ["# MMA-SORT with OGAA OFF and with ADFM OFF, 121 test sequences", "", f"Written {stamp}. Our own run.", "",
          f"- **OGAA and ADFM are {LABEL}.** The weights were trained with both parts ON. The change may therefore be larger than the real contribution of the part.",
          "- **Two computers.** The 40 sequences of `eval_seqs.txt` were run on the first computer (NVIDIA RTX A4000), the 81 of `rest_seqs.txt` on the second (NVIDIA GRID T4-2Q). "
          "All three versions of a sequence come from the same computer, so every sequence is compared within one computer.",
          "- **The full model in this file is not the old full model.** The six older ablation runs (Motion Re-ID, Association2, Appearance Re-ID, KalmanFilter, Association1, Association3 OFF) "
          "stay in their own table, `outputs/20261224-2038_ablation_121/ABLATION.md`, with the old full model from the first computer (HOTA 56.13 colour, 66.65 thermal).",
          "- Same code, weights, settings and scoring in all runs. Before scoring, the saved scores of the first computer were calculated again and came out equal.", "", explain, "",
          "## Table 1. MAIN: all 121 sequences (40 first computer, 81 second computer)", ""]
    for c in CAMERAS:
        md += [f"### {CAMERA[c]}", "", *table(t_all, c), ""]
    md += ["### Colour and thermal scored together", "", "All 242 pairs of sequence and camera as one benchmark, not an average of the two cameras.", "", *table(t_all, "both"), ""]
    for t, name in ((t_new, "2a. The 81 sequences alone (second computer)"), (t_old, "2b. The 40 sequences alone (first computer)")):
        md += [f"## Table {name}", ""]
        for c in CAMERAS:
            md += [f"### {CAMERA[c]}", "", *table(t, c), ""]
    md += ["### Does the direction of the change agree?", "", "| Camera | Run | " + " | ".join(COLS) + " |", "| --- | --- |" + " --- |" * len(COLS)]
    for c in CAMERAS:
        for v in OFF:
            cells = []
            for f in FIELDS:
                x, y = (sign(t[v, c][f] - t["FULL_MODEL", c][f]) for t in (t_new, t_old))
                cells.append("yes" if x == y else "one is 0" if 0 in (x, y) else "**no**")
            md.append(f"| {CAMERA[c]} | {VERSIONS[v]} | " + " | ".join(cells) + " |")
    md += ["", "## Table 3. Effect of the computer", "", "The full model on the same 81 sequences, with the same code, weights and settings. In brackets: second computer minus first computer.", "",
           "| Camera | Computer | " + " | ".join(COLS) + " |", "| --- | --- |" + " ---: |" * len(COLS)]
    for c in CAMERAS:
        md.append(f"| {CAMERA[c]} | First | " + " | ".join(text(f, t_first_pc["FULL_MODEL", c][f]) for f in FIELDS) + " |")
        md.append(f"| {CAMERA[c]} | Second | " + " | ".join(f"{text(f, t_new['FULL_MODEL', c][f])} ({change(f, t_new['FULL_MODEL', c][f], t_first_pc['FULL_MODEL', c][f])})" for f in FIELDS) + " |")
    md += ["", "**Each change of table 1 beside this effect.** Compared without the sign. The effect was measured on 81 sequences, the change on 121. "
           "It is one repetition on one other computer, so it is only a rough measure of the uncertainty.", "", "| Camera | Run | " + " | ".join(COLS) + " |", "| --- | --- |" + " --- |" * len(COLS)]
    for c in CAMERAS:
        for v in OFF:
            cells = []
            for f in FIELDS:
                d, e = abs(t_all[v, c][f] - t_all["FULL_MODEL", c][f]), abs(pc[c][f])
                cells.append(("larger" if d > e + 1e-9 else "**smaller**" if d < e - 1e-9 else "equal") + f" ({text(f, d)} / {text(f, e)})")
            md.append(f"| {CAMERA[c]} | {VERSIONS[v]} | " + " | ".join(cells) + " |")
    md += ["", "In brackets: size of the change / size of the computer effect.", "", "## Table 4. HOTA in the single sequences, against the full model", "",
           "| Camera | Run | Sequences | Better | Worse | Same | Median change |", "| --- | --- | --- | ---: | ---: | ---: | ---: |"]
    counts = {}
    for c in CAMERAS:
        for v in OFF:
            for label, seqs in (("all 121", every), ("81", done), ("40", first)):
                d = [single[v, c][s]["HOTA"] - single["FULL_MODEL", c][s]["HOTA"] for s in seqs]
                counts[f"{v}_{c}_{label}"] = k = {"better": sum(sign(x) > 0 for x in d), "worse": sum(sign(x) < 0 for x in d), "same": sum(sign(x) == 0 for x in d), "median": statistics.median(d)}
                md.append(f"| {CAMERA[c]} | {VERSIONS[v]} | {label} | {k['better']} | {k['worse']} | {k['same']} | {change('HOTA', k['median'], 0)} |")
    md += ["", "\"Same\" means exactly equal. No statistical test was made.", "", "## Which sequences ran on which computer", "",
           f"- **First computer, {len(first)}:** " + ", ".join(first), f"- **Second computer, {len(done)}:** " + ", ".join(done), "",
           f"Code: git commits 9bd0064 (first computer), {', '.join(x[:7] for x in progress.get('git_commits', []))} (second computer).", ""]
    (out / "ABLATION_OGAA_ADFM.md").write_text("\n".join(md), encoding="utf-8", newline="\n")

    sets = (("all 121", t_all, every), ("81, second computer", t_new, done), ("40, first computer", t_old, first))
    rows = [[name, c, VERSIONS[v], LABEL if v in OFF else "every system ON", len(seqs) * (2 if c == "both" else 1),
             *(x for f in FIELDS for x in (text(f, t[v, c][f]), "" if v == "FULL_MODEL" else change(f, t[v, c][f], t["FULL_MODEL", c][f])))]
            for name, t, seqs in sets for c in (*CAMERAS, "both") for v in VERSIONS]
    rows += [["81, first computer (old full model)", c, "Full model", "every system ON", len(done), *(x for f in FIELDS for x in (text(f, t_first_pc["FULL_MODEL", c][f]), ""))] for c in CAMERAS]
    write_csv(out / "ABLATION_OGAA_ADFM.csv", ["set", "camera", "run", "note", "sequences", *(x for f in FIELDS for x in (f, f"{f}_change"))], rows)
    write_csv(out / "per_sequence.csv", ["camera", "sequence", "computer", "run", "frames", *FIELDS, "HOTA_change"],
              [[c, s, "first" if s in first else "second", VERSIONS[v], expected_length(s), *(text(f, single[v, c][s][f]) for f in FIELDS),
                "" if v == "FULL_MODEL" else change("HOTA", single[v, c][s]["HOTA"], single["FULL_MODEL", c][s]["HOTA"])] for c in CAMERAS for v in VERSIONS for s in every])
    key = lambda t: {f"{v}_{c}": x for (v, c), x in t.items()}
    write_json(out / "all_scores.json", {"all_121": key(t_all), "second_computer_81": key(t_new), "first_computer_40": key(t_old), "old_full_model_on_the_81": key(t_first_pc),
                                         "HOTA_counts": counts, "per_sequence": key(single)})
    for p in out.glob("partial_*.md"):
        p.unlink()
    sums(out)
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
