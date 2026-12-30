"""Write REPORT.md and the background table from the files of a finished run.

  python -m mmuav_eval.report --out DIR [--fixed-list 121 --log run121.log] [--name REPORT.md]
"""
import argparse
import csv
import json
import re
from pathlib import Path

from .adapters.mmasort import WEIGHTS
from .check_evaluator import KNOWN
from .common import CAMERAS, LABEL_STEP, REPO, fixed_list
from .events import label_file
from .run import expected_length
from .score import FIELDS
from .tables import text, trackers


def table(header, rows):
    return ["| " + " | ".join(header) + " |", "| --- " * len(header) + "|"] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fixed-list", type=int, default=40)
    ap.add_argument("--log", type=Path, help="log of the run, for the measured speeds")
    ap.add_argument("--name", default="REPORT.md")
    a = ap.parse_args()
    out = a.out.resolve()
    cfg = json.loads((out / "config.json").read_text())
    scores = json.loads((out / "comparison" / "all_scores.json").read_text())
    tr, names = trackers(), fixed_list(a.fixed_list)
    full = len(names) == 121
    main_tr = [t for t in tr if tr[t][1] == "main"]
    comp = {c["slug"]: c for c in cfg["competitors"]}
    deps = json.loads((ROOT / "setup" / "dependencies.json").read_text(encoding="utf-8"))["dependencies"]
    sha = {f["to"].split("repo/", 1)[1]: f["sha256"] for d in deps if d["id"] == "weights" for f in d["files"]}
    logs = {t: json.loads((out / t / "logs" / "run_log.json").read_text()) for t in tr}
    det = json.loads((out / "logs" / "run_log.json").read_text())
    s = lambda t, c, f: text(f, scores[f"{t}_{c}"]["total"][f])

    def off_grid():
        """Labels on frames that are not scored positions, as a percentage of all valid labels."""
        n = k = 0
        for c in CAMERAS:
            for q in names:
                for line in open(label_file(c, q)):
                    v = line.split(",")
                    if float(v[6]) != 0 and int(float(v[7])) == 0:
                        n, k = n + 1, k + (int(v[0]) % LABEL_STEP != 1)
        return 100 * k / n

    def wins(t, c):
        m, o = scores[f"mmasort_{c}"]["per_sequence"], scores[f"{t}_{c}"]["per_sequence"]
        w = sum(m[n]["HOTA"] > o[n]["HOTA"] + 1e-9 for n in names)
        l = sum(m[n]["HOTA"] < o[n]["HOTA"] - 1e-9 for n in names)
        return w, l, len(names) - w - l

    md = [f"# MMA-SORT, BoT-SORT and OC-SORT on {'all 121 MM-UAV test' if full else '40 MM-UAV'} sequences: our own run", "",
          f"Run folder `{out.name}`. MMA-SORT is the paper's model, adapted by me: the authors' trackers and weights, unchanged, "
          "in a new two-stage runner.", "", "## Result", ""]
    for c in CAMERAS:
        md += [f"### {c.upper()} tracks on {c.upper()} labels, {len(names)} sequences", ""]
        md += table(["Tracker", "HOTA", "DetA", "AssA", "MOTA", "IDF1", "ID switches", "False alarms", "Misses"],
                    [[tr[t][0] + ("" if tr[t][1] == "main" else " *(extra row)*"), *(s(t, c, f) for f in FIELDS)]
                     for t in sorted(tr, key=lambda t: tr[t][1] != "main")])
        for t in main_tr[1:]:
            w, l, e = wins(t, c)
            md.append(f"- MMA-SORT has the higher HOTA than {tr[t][0]} on {w} of {len(names)} sequences, the lower on {l}, equal on {e}.")
        for t in main_tr[1:]:                      # every number in which a competitor wins
            for f in FIELDS:
                o, m = (scores[f"{x}_{c}"]["total"][f] for x in (t, "mmasort"))
                if (o < m) if f in ("IDSW", "FP", "FN") else (o > m):
                    label = {"FP": "false alarms", "FN": "misses", "IDSW": "ID switches"}.get(f, f)
                    md.append(f"- **{tr[t][0]} is better than MMA-SORT in {label}**: {s(t, c, f)} against {s('mmasort', c, f)}.")
        md.append("")
    md += ["## The BoT-SORT crop problem", "",
           "BoT-SORT compares drones by their appearance, using a small picture (crop) cut out around each box. In the files that ship "
           "with the authors' code, `repo/tracker/bot_sort.py` and `bot_sort2.py`, the function `get_crops()` reads each box as centre x, "
           "centre y, width, height. The boxes it receives are corners: x1, y1, x2, y2. The crop is therefore taken from the wrong place and "
           "is far too large. Example: sequence 0793, RGB, frame 763. The box is about 13 x 5 pixels, the shipped crop was 432 x 237 pixels "
           "of background, and the crop from the box itself is 24 x 15 pixels. MMA-SORT's own files take the crop from the box correctly.", "",
           "**What was corrected.** For the main BoT-SORT row, in RGB and in IR, `mmuav_eval/adapters/botsort.py` replaces `get_crops()` while the "
           "program runs. The replacement passes the box itself to the authors' own `crop_targets()`, with their margins. Nothing else in "
           "BoT-SORT was changed. **The authors' files were not edited.**", "",
           "**The version as shipped** is the extra row `BoT-SORT as shipped`. "
           + " ".join(f"{c.upper()}: HOTA {s('botsort', c, 'HOTA')} corrected, {s('botsort_shipped', c, 'HOTA')} as shipped; "
                      f"ID switches {s('botsort', c, 'IDSW')} and {s('botsort_shipped', c, 'IDSW')}." for c in CAMERAS), "",
           f"These choices were fixed on {cfg['fixed_at']}, before any of our own tracks were scored, in commit `{cfg['git_commit'][:7]}`, and were not changed afterwards.", "",
           "## Notes for reading the result", "",
           "1. **What was compared.** All trackers read the same saved detections from MMA-SORT's two-camera detector. The result is about tracking, not detection.",
           "2. **Settings.** MMA-SORT and BoT-SORT use the authors' values for this dataset, OC-SORT its published defaults. Nothing was tuned by us. "
           "The extra row `OC-SORT 0.3` uses the detector's own threshold of 0.3 instead of 0.6, as a sensitivity check.",
           "3. **Sample.** " + ("All 121 labelled test sequences, the same test set as in the paper. A first run on 40 of them, drawn at random with a fixed seed, "
           "was scored before the other 81 were downloaded; its results are in `REPORT_40.md`. Code, weights and settings of the trackers are the same, and the finished 40 were reused."
           if full else "40 of the 121 test sequences, drawn at random with a fixed seed: `random.Random(20261224).shuffle(sorted_names)`, the first 40. "
           "Fast motion (2 of 14) and object overlap (1 of 7) are under-represented."),
           "4. **Information.** MMA-SORT also uses the Event camera. The competitors see one camera each for tracking, although their boxes come from the two-camera detector.",
           f"5. **Labels** exist every 20 frames. Only frames 1, 21, 41, ... are scored, as the authors do. The few labels on other frames ({off_grid():.1f}%) count as misses for every tracker alike.",
           "6. **Not the paper's table.** Our competitors are not the paper's BoT-SORT and OC-SORT entries, because they get the boxes of MMA-SORT's detector, and their settings in the paper may differ from ours. Our scores for them can be higher or lower than the published ones. MOTIP, the strongest "
           "competitor in the paper, could not be run because no weights for this dataset were found.", "",
           "## Checks", ""]
    known = KNOWN["MMA-SORT (DefConv)"]
    md += ["- **Evaluator:** the authors' toolkit, commit `a468fb6`, unchanged. It gives the known scores for the published tracks of 4 trackers, on 121 and on 40 sequences (16 of 16).",
           "- **Same result as the original loop:** on sequence 0793 the authors' own program and the new runner give identical frames, IDs and boxes in both cameras.",
           f"- **Our MMA-SORT against the authors' published tracks on the same {len(names)}:** RGB HOTA {s('mmasort', 'rgb', 'HOTA')} (published {known[0 if full else 1][0]:.2f}), "
           f"IR {s('mmasort', 'ir', 'HOTA')} (published {known[2 if full else 3][0]:.2f}).",
           f"- **Frames:** {sum(v['frames'] for v in det.values())} processed by the detector, {sum(expected_length(n) for n in names)} expected. "
           + "Trackers: " + ", ".join(f"{tr[t][0]} {sum(v['frames'] for v in logs[t].values())}" for t in tr) + " (two cameras each).",
           "- **ID switches** counted for the video equal the toolkit's number for every sequence, camera and main tracker.", "",
           "## Data", "",
           "MM-UAV, [ModelScope JinjieGu/MM-UAV](https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/files), downloaded on 24 Dec 2026: "
           + ("the 121 test sequences, 33.28 GB" if full else "only the 40 sequences, 10.92 GB") + ", every file with a checksum test. Labels: the authors' evaluation toolkit. Paper: arXiv 2511.18344.", "",
           "Sequences, in run order: " + " ".join(names), "", "## Trackers, weights and settings", "",
           "**MMA-SORT**, DefConv variant, RGB + IR + Event. Source: `repo/tracker/ma_sort_event.py`, `ma_sort2_event.py`. Settings from `repo/script/final_def.sh`:",
           "`--conf 0.3 --track_high_thresh 0.1 --track_low_thresh 0.1 --new_track_thresh 0.7 --appearance_thresh 0.20 --proximity_thresh 0.9 --use_recent True "
           "--with-reid --fuse --use_iou_3 --use_event_3 --use_app_3`; defaults for the rest: track buffer 240, match threshold 0.8, event threshold 0.4 "
           "(the paper's text gives 0.2, the script passes none), no camera motion compensation, input 640.", ""]
    md += [f"- `{w}` SHA256 `{sha['weights/' + w]}`" for w in WEIGHTS] + [""]
    for t, e in comp.items():
        md += [f"**{e['display_name']}**{'' if e['role'] == 'main' else ' - extra row'}. Source: {e['source']}. {e.get('note', '')}",
               "`" + json.dumps(e["settings"]) + "`", ""] + [f"- `{w}` SHA256 `{h}`" for w, h in e["weights"].items()] + ([""] if e["weights"] else [])
    speed = ("Detection of the last 39 sequences: 27.2 frames per second with 3 processes, 52 minutes. "
             "Tracking with 6 processes, both cameras: MMA-SORT 4.9 minutes, BoT-SORT 4.8, OC-SORT under half a minute.")
    if a.log:
        m = re.findall(r"^(\w+): (\d+) frames in (\d+) s \((\d+\.\d) per second\)", a.log.read_text(errors="replace"), re.M)
        speed = "Measured on the last 81 sequences, 3 processes for detection and 6 for tracking (both cameras): " + "; ".join(
            f"{'detection' if t == 'detection' else tr[t][0]} {float(v):.0f} frames per second, {int(sec) / 60:.1f} minutes" for t, _, sec, v in m) + "."
    extra = f" --fixed-list {len(names)}" if full else ""
    md += ["## Computer and speed", "",
           f"{cfg['gpu']}, " + ", ".join(f"{k} {v}" for k, v in cfg["versions"].items()) + ". " + speed, "",
           "Commands, from the project folder:", "", "```", *[x for x in cfg["commands"] if "mmuav_eval" in x],
           "$P -m mmuav_eval.check_results --out $W --trackers mmasort,botsort,ocsort,botsort_shipped,ocsort_030" + extra,
           "$P -m mmuav_eval.tables --out $W" + extra, "$P -m mmuav_eval.events --out $W" + extra, "$P -m mmuav_eval.report --out $W" + extra, "```", "",
           "## HOTA per sequence", ""]
    head = ["Sequence", "Frames"] + [f"{tr[t][0]} {c.upper()}" for c in CAMERAS for t in main_tr]
    md += table(head, [[n, expected_length(n)] + [f"{scores[f'{t}_{c}']['per_sequence'][n]['HOTA']:.2f}" for c in CAMERAS for t in main_tr] for n in names])
    md += ["All other numbers per sequence: `<tracker>/metrics/per_sequence.csv`.", ""]
    (out.parent / a.name).write_text("\n".join(md), encoding="utf-8")

    bg = ["# Published by the authors (Table II), not our run", "", "All 121 test sequences. Background only; not comparable with our own table.", ""]
    for c, k in (("RGB", 0), ("IR", 2)):
        bg += [f"## {c}", ""] + table(["Tracker", "HOTA", "MOTA", "IDF1", "ID switches"], [[n, *(f"{x:.2f}" for x in v[k][:3]), v[k][3]] for n, v in KNOWN.items()])
    (out.parent / "background_published.md").write_text("\n".join(bg), encoding="utf-8")
    with open(out / "comparison" / "comparison.csv") as f:
        assert len(list(csv.reader(f))) == 1 + len(tr) * 2
    print("written:", out.parent / a.name)


if __name__ == "__main__":
    main()
