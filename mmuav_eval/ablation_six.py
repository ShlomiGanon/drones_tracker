"""Six runs of MMA-SORT, each with one system of the paper's diagrams switched off.

  python -m mmuav_eval.ablation_six fix    --base RUN --out DIR --work WORK [--workers N]
  python -m mmuav_eval.ablation_six reach  --base RUN --out DIR --seq 0335 [--frames 500]
  python -m mmuav_eval.ablation_six track  --work WORK --run KalmanFilter_OFF
  python -m mmuav_eval.ablation_six score  --out DIR [--notes FILE]

fix:   writes the list of the six runs, before any score is calculated.
reach: counts the real calls in the RGB and the IR branch, to show that each switch reaches both.
The first three runs were tracked by ablation.py; their files stay in DIR. The tracks of the
other three are in WORK. RUN is only read.
"""
import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from . import ablation
from .ablation import CAMERA, NAMES, PAPER_FULL, PAPER_NO_EVENT, PAPER_ROWS, count, entry
from .common import CAMERAS, ROOT, fixed_list, write_json
from .run import expected_length, make_adapter, run_stage, track_file

FRAMEWORK, MMASORT = "Framework.png", "MMA-SORT.png"
RUNS = (   # folder, switch, name in the diagram, what is said beside the name, diagram, folder before the renaming, meaning
    ("Motion_Re-ID_OFF", "MREID", "Motion Re-ID", "", FRAMEWORK, "1_MREID_OFF", "The motion cue from the event camera is not used. New tracks are confirmed by IoU and appearance."),
    ("Association2_OFF", "A2", "Association2", "", MMASORT, "2_A2_OFF", "The stage that re-links lost tracks by appearance is skipped."),
    ("Appearance_Re-ID_OFF", "AREID", "Appearance Re-ID", "Association2 is then also OFF, because it uses only appearance", FRAMEWORK, "3_AREID_OFF",
     "No appearance matching in any stage."),
    ("KalmanFilter_OFF", "KF", "KalmanFilter", "", f"{FRAMEWORK} and {MMASORT}", None, "No prediction. The last observed box is used as the predicted box."),
    ("Association1_OFF", "A1", "Association1", "", MMASORT, None, "The stage is skipped. All tracks and detections go to Association2."),
    ("Association3_OFF", "A3", "Association3", "new tracks are confirmed by plain IoU only", MMASORT, None,
     "The stage uses no appearance and no motion: new tracks are confirmed by plain IoU only. It is not removed completely, because then no new track could ever be confirmed."),
)
INFO = {r[0]: r for r in RUNS}
SLUG = "mmasort"        # the full model; run.py uses the authors' original classes for this name
TRACK = "tracker"       # any other name: run.py uses the switchable copy


def title(run):
    return f"{INFO[run][2]} OFF" + (f" ({INFO[run][3]})" if INFO[run][3] else "")


def change(field, new, old):
    text = ablation.change(field, new, old)
    return "0" if text in ("+0", "+0.00", "-0.00") else text


def git(*x):
    return subprocess.run(["git", "-C", str(ROOT), *x], capture_output=True, text=True, check=True).stdout.strip()


def fix(a):
    if git("status", "--porcelain", "--", "mmuav_eval", "repo"):
        raise SystemExit("STOP: the code has changes that are not committed")
    commit, now = git("rev-parse", "HEAD"), time.strftime("%Y-%m-%d %H:%M:%S")
    if (a.out / "runs_all_6.json").exists():      # the list stays as it was fixed; only the settings of new runs are written
        print("the list of the six runs is already fixed and is not changed")
    else:
        write_json(a.out / "runs_all_6.json", {
            "fixed_at": now, "note": "The complete list of the six runs, fixed before any score was calculated. Every result is reported.",
            "full_model": str(a.base / SLUG), "work": str(a.work), "git_commit_runs_1_to_3": json.loads((a.out / "runs.json").read_text())["git_commit"],
            "runs": [{"folder": r[0], "switched_off": r[2], "started_as": r[5]} for r in RUNS]})
    for run, off, name, *_ in (r for r in RUNS if r[5] is None):
        write_json(a.work / run / "config.json", {"run": run, "fixed_at": now, "git_commit": commit, "workers": a.workers, "sequences": fixed_list(121),
                                                  "entry": entry(TRACK, off, a.base, title(run))})
    print(f"fixed: {', '.join(INFO)} at commit {commit[:7]}")
    return 0


def track(a):
    c = json.loads((a.work / a.run / "config.json").read_text())
    tool, off = make_adapter(TRACK, c["entry"]), INFO[a.run][1]        # the same call as in every process of the run
    if type(tool).__name__ != "SwitchableAdapter" or off in tool.on:
        raise SystemExit(f"STOP: the runner does not switch {off} off")
    print(f"{title(a.run)}: the runner uses {type(tool).__name__} for RGB and IR, systems on: {', '.join(tool.on)}", flush=True)
    return 0 if run_stage("track", a.work / a.run, a.seqs.split(",") if a.seqs else c["sequences"], c["workers"], slug=TRACK, entry=c["entry"]) else 1


# ---------------------------------------------------------------- does the switch reach both branches?
def reach(a):
    from . import authors
    from .detect import detection_file, load_detections
    from .sequences import images, load_sequence

    authors.prepare()
    _, args = authors.settings()
    from tracker import kalman_filter, matching

    from .mmasort.tracker import make_tracker
    calls, stage = Counter(), {0.8: "Association1", 0.5: "Association2", 0.7: "Association3"}

    def wrap(owner, name, label):
        old = getattr(owner, name)

        def new(*x, **k):
            calls[label(*x, **k) if callable(label) else label] += 1
            return old(*x, **k)
        setattr(owner, name, new)

    wrap(matching, "linear_assignment", lambda cost, thresh: stage[thresh])
    wrap(matching, "embedding_distance", "appearance distance")
    wrap(matching, "motion_distance", "motion distance")
    for m in ("initiate", "update", "predict", "multi_predict"):
        wrap(kalman_filter.KalmanFilter, m, "KalmanFilter")
    seq, bad, res = load_sequence(a.seq), 0, {}
    print(f"Calls counted on sequence {a.seq}, frames 1-{a.frames}. RGB branch: ma_sort_event.py, IR branch: ma_sort2_event.py")
    for run in (None, *INFO):
        on = entry(SLUG, INFO[run][1] if run else None, a.base)["on"]
        for cam in CAMERAS:
            det = load_detections(detection_file(a.base, a.seq, cam))[:a.frames]
            t = make_tracker(cam, args, tuple(on), frame_rate=30)
            for n in ("encoder", "encoder_event"):
                wrap(t, n, {"encoder": "Appearance Re-ID network", "encoder_event": "Motion Re-ID network"}[n])
            calls.clear()
            used = 0
            for d, (i, e) in zip(det, images(seq.frames[cam][:a.frames], seq.frames["event"][:a.frames])):
                if len(d):
                    t.update(d.copy(), i, e)
                    used += 1
            c = res[run, cam] = dict(calls)
            file = {type(t).__mro__[1].__module__.split(".")[-1]}
            get = lambda k: c.get(k, 0)
            full = res[None, cam]
            ok = {None: all(get(k) for k in ("Association1", "Association2", "Association3", "appearance distance", "motion distance", "KalmanFilter",
                                             "Appearance Re-ID network", "Motion Re-ID network")),
                  "MREID": not get("motion distance") and not get("Motion Re-ID network"),
                  "A2": not get("Association2"),
                  "AREID": not get("appearance distance") and not get("Appearance Re-ID network") and not get("Association2"),
                  "KF": not get("KalmanFilter"), "A1": not get("Association1"),
                  "A3": not get("motion distance") and get("Association3") == used and get("appearance distance") == 2 * used < full["appearance distance"],
                  }[INFO[run][1] if run else None]
            ok = ok and file == {"ma_sort_event" if cam == "rgb" else "ma_sort2_event"}
            bad += not ok
            print(f"{(title(run) if run else 'Full model')} | {cam.upper()} branch, {file.pop()}.py | "
                  f"{'all systems used' if not run else 'OFF in ' + cam.upper() + ': yes'}{'' if ok else ' - NOT CONFIRMED'} | "
                  + ", ".join(f"{k} {get(k)}" for k in full) + f" | {used} frames with boxes")
    print("ALL OK: every switch reaches both branches" if not bad else f"{bad} PROBLEMS")
    return bool(bad)


# ---------------------------------------------------------------- scores
def verdict(f, new, old):
    d = (new - old) * (-1 if f in NAMES else 1)
    return "same" if abs(d) < 0.005 else "better" if d > 0 else "worse"


def sentence(run, new, old, text):
    part = {v: [f"{NAMES.get(f, f)} {change(f, new[f], old[f])}" for f in new if verdict(f, new[f], old[f]) == v] for v in ("better", "worse", "same")}
    s = [f"better: {', '.join(part['better']) or 'nothing'}", f"worse: {', '.join(part['worse']) or 'nothing'}"]
    return f"- **{INFO[run][2]} OFF** - " + "; ".join(s + ([f"same: {', '.join(x.split(' +')[0] for x in part['same'])}"] if part["same"] else [])) + "."


def places(a, fixed):
    """run -> (folder that holds the tracker folder, tracker folder)"""
    work, out = Path(fixed["work"]), {}
    for r in RUNS:
        out[r[0]] = (work / r[0], TRACK) if r[5] is None else (a.out, r[0])
    return out


def different(where, base, runs, names):
    """Per run and per camera: how many track files differ from the full model. None at all means that the switch may have been ignored there."""
    lines, warn = ["Track files that differ from the full model, counted for each camera on its own"], []
    for r in runs:
        for c in CAMERAS:
            n = sum(track_file(*where[r], c, s).read_bytes() != track_file(base, SLUG, c, s).read_bytes() for s in names)
            lines.append(f"{'OK     ' if n else 'WARNING'} {r}, {CAMERA[c].lower()}: {n} of {len(names)}" + ("" if n else " - ALL TRACKS EQUAL THE FULL MODEL"))
            warn += [] if n else [f"{r} ({CAMERA[c].lower()})"]
    return lines, warn


def score(a):
    from .events import boxes_by_frame, label_file, match_sequence
    from .score import FIELDS, combine, evaluate, flat
    from .tables import text, write_csv

    fixed = json.loads((a.out / "runs_all_6.json").read_text())
    base, names, runs = Path(fixed["full_model"]).parent, fixed_list(121), list(INFO)
    if "ALL OK" not in (a.out / "checks" / "switches_both_cameras.txt").read_text():
        sys.exit("STOP: it is not shown that every switch reaches both cameras")
    where = {**places(a, fixed), "full": (base, SLUG)}
    missing = [(r, c, s) for r in runs for c in CAMERAS for s in names for k in ("tracks_full", "tracks_scored") if not track_file(*where[r], c, s, k).exists()]
    if missing:
        sys.exit(f"STOP: {len(missing)} track files are missing, for example {missing[0]}. Nothing was scored.")
    lines, warn = different(where, base, runs, names)
    (a.out / "checks" / "tracks_differ_per_camera.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if warn:
        sys.exit("STOP: nothing was scored. The switch did not change any track in: " + ", ".join(warn))
    jobs = {(r, c): (str(where[r][0]), where[r][1], f"tracks_scored/{c}", c) for r in ("full", *runs) for c in CAMERAS}
    raw = evaluate(jobs, names, workers=14, chunk=5)
    total = {k: flat(combine(raw[k], names)) for k in jobs}
    single = {k: {s: flat(raw[k][s]) for s in names} for k in jobs}
    old = json.loads((base / "comparison" / "all_scores.json").read_text())
    for c in CAMERAS:
        if old[f"{SLUG}_{c}"] != {"total": total["full", c], "per_sequence": single["full", c]}:
            sys.exit(f"STOP: scoring the existing tracks of the full model again does not give the existing result ({c})")
    print("Scores of the full model, calculated again from its existing tracks: equal to the existing result, in total and in every sequence")

    bad, label = 0, {f: NAMES.get(f, f) for f in FIELDS}
    for r in runs:
        folder, rows = a.out / r, []
        write_csv(folder / "summary.csv", ["camera", "sequences", *FIELDS], [[c, len(names), *(text(f, total[r, c][f]) for f in FIELDS)] for c in CAMERAS])
        write_csv(folder / "per_sequence.csv", ["camera", "sequence", "frames", *FIELDS],
                  [[c, s, expected_length(s), *(text(f, single[r, c][s][f]) for f in FIELDS)] for c in CAMERAS for s in names])
        for c in CAMERAS:
            for s in names:
                ev = match_sequence(boxes_by_frame(label_file(c, s), labels=True), boxes_by_frame(track_file(*where[r], c, s, "tracks_scored")))[1]
                bad += sum(e["event"] == "ID SWITCH" for e in ev) != single[r, c][s]["IDSW"]
                rows += [[c, s, e["frame"], r, e["event"], e["gt"], e["old"], e["new"], *e["box"]] for e in ev]
        write_csv(where[r][0] / where[r][1] / "all_events.csv",
                  ["camera", "sequence", "frame", "tracker", "event", "label_id", "old_id", "new_id", "x", "y", "w", "h"], rows)
        config(a, r, fixed, where[r], base)
        md = [f"# {title(r)}", "", INFO[r][6], "", "Compared with the full model of MMA-SORT. All 121 test sequences, the same saved detections and the same scoring. Our own run.",
              "HOTA, DetA, AssA, MOTA and IDF1 are in percent, and higher is better. For ID switches, false alarms and misses, lower is better.", ""]
        for c in CAMERAS:
            b, w, e = count(single, r, c, names)
            md += [f"## {CAMERA[c]}", "", "| Score | Full model | This run | Change | |", "| --- | ---: | ---: | ---: | --- |"]
            md += [f"| {label[f]} | {text(f, total['full', c][f])} | {text(f, total[r, c][f])} | {change(f, total[r, c][f], total['full', c][f])} | "
                   f"{verdict(f, total[r, c][f], total['full', c][f])} |" for f in FIELDS]
            md += ["", f"HOTA in the single sequences: better in {b}, worse in {w}, the same in {e}.", ""]
        (folder / "SCORES.md").write_text("\n".join(md), encoding="utf-8")
    if bad:
        sys.exit(f"STOP: the ID switches of {bad} sequences differ from the toolkit")
    print("ID switches in the events files equal the toolkit in every sequence")

    md = ["# Ablation of MMA-SORT on all 121 test sequences", "",
          "Six runs. Each run switches off one system, in both the RGB and the IR branch, and everything else stays ON.",
          "All rows are our own runs on the same saved detections, with the same scoring. The full model is the existing result; it was not run again.",
          f"The list of runs was fixed on {fixed['fixed_at']}, before any score was calculated. Nothing was tuned, and every result is shown as it is.", "",
          "HOTA, DetA, AssA, MOTA and IDF1 are in percent, and higher is better. For ID switches, false alarms and misses, lower is better.",
          "In brackets: the change from the full model, calculated before rounding.", "",
          "- Appearance Re-ID OFF: Association2 is then also OFF, because it uses only appearance.",
          "- Association3 OFF: new tracks are confirmed by plain IoU only. Removing the stage completely would stop new tracks from ever being confirmed.", ""]
    table = [["camera", "run", "note", *(x for f in FIELDS for x in (f, f"{f}_change")), "HOTA_better_sequences", "HOTA_worse_sequences", "HOTA_same_sequences"]]
    for c in CAMERAS:
        md += [f"## {CAMERA[c]}", "", "| Run | " + " | ".join(label[f] for f in FIELDS) + " | HOTA better / worse / same (sequences) |", "| --- |" + " ---: |" * (len(FIELDS) + 1)]
        md.append("| **Full model** | " + " | ".join(text(f, total["full", c][f]) for f in FIELDS) + " | |")
        table.append([c, "Full model", "", *(x for f in FIELDS for x in (text(f, total["full", c][f]), "")), "", "", ""])
        for r in runs:
            n, o, k = total[r, c], total["full", c], count(single, r, c, names)
            star = " (Association2 also OFF)" if INFO[r][1] == "AREID" else " (plain IoU only)" if INFO[r][1] == "A3" else ""
            md.append(f"| {INFO[r][2]} OFF{star} | " + " | ".join(f"{text(f, n[f])} ({change(f, n[f], o[f])})" for f in FIELDS) + f" | {k[0]} / {k[1]} / {k[2]} |")
            table.append([c, f"{INFO[r][2]} OFF", INFO[r][3], *(x for f in FIELDS for x in (text(f, n[f]), change(f, n[f], o[f]))), *k])
        md += ["", *(sentence(r, total[r, c], total["full", c], text) for r in runs), ""]
    write_csv(a.out / "ABLATION.csv", table[0], table[1:])
    md += ["## Where the names come from", "", "The names are those of the diagrams `assets/Framework.png` and `assets/MMA-SORT.png` in the authors' repository.", "",
           "| Name | Diagram |", "| --- | --- |", *(f"| {r[2]} | {r[4]} |" for r in RUNS), "",
           'In `MMA-SORT.png` the networks behind Motion Re-ID and Appearance Re-ID are called "Motion Extractor" and "Appearance Extractor".', "",
           "## Motion Re-ID OFF beside the paper", "", 'The paper\'s row is "+MMA-SORT (without Event)" in Table III, published by the authors. '
           "The effect of the event cue is the last row of Table III minus this row, and in our runs the full model minus Motion Re-ID OFF.", "",
           "| Camera | Score | Paper, without event | Our Motion Re-ID OFF | Difference | Effect of the event cue in the paper | Effect in our runs |", "| --- | --- |" + " ---: |" * 5]
    for c in CAMERAS:
        for f in ("HOTA", "MOTA", "IDF1", "IDSW"):
            p, q, o, u = PAPER_NO_EVENT[c][f], PAPER_FULL[c][f], total["Motion_Re-ID_OFF", c][f], total["full", c][f]
            md.append(f"| {CAMERA[c]} | {label[f]} | {text(f, p)} | {text(f, o)} | {change(f, o, p)} | {change(f, q, p)} | {change(f, u, o)} |")
    md += ["", *(Path(a.notes).read_text(encoding="utf-8").rstrip().split("\n") if a.notes else []), "",
           "## OGAA and ADFM", "", "**Published by the authors, not our run** (arXiv 2511.18344v3, Table III, deformable convolution).", "",
           "OGAA and ADFM are parts of the detector network. They cannot be switched off without training a new detector, so we did not run them.", "",
           "| Step in the paper | Colour HOTA | Colour MOTA | Colour IDF1 | Colour ID switches | Thermal HOTA | Thermal MOTA | Thermal IDF1 | Thermal ID switches |", "| --- |" + " ---: |" * 8]
    for n, x, y in PAPER_ROWS:
        md.append(f"| {n} | " + " | ".join(f"{v[1]:.2f} | {v[0]:.2f} | {v[2]:.2f} | {v[3]}" for v in (x, y)) + " |")
    md += ["", "In these three rows the paper tracks with BoT-SORT without an appearance model, not with MMA-SORT.", "",
           "**This table is not directly comparable with ours.** The paper starts with a simple system and adds parts step by step. We start with the full system and remove one part at a time.", ""]
    (a.out / "ABLATION.md").write_text("\n".join(md), encoding="utf-8")
    write_json(a.out / "all_scores.json", {f"{r}_{c}": {"total": total[r, c], "per_sequence": single[r, c]} for r, c in jobs})
    print("\n".join(md))
    return 0


def config(a, r, fixed, where, base):
    """config.json of the run: a short one for runs 4 to 6, the same lines in front of the existing one for runs 1 to 3."""
    path = a.out / r / "config.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    head = {"run": r, "switched_off": INFO[r][2], "diagram": INFO[r][4], "also": INFO[r][3], "meaning": INFO[r][6],
            "OFF in RGB": "yes", "OFF in IR": "yes", "shown_by": "checks/switches_both_cameras.txt",
            "detections": f"the saved detections of {base.name}, not run again", "tracks_and_logs": str(where[0] / where[1])}
    if INFO[r][5] is None:
        c = json.loads((where[0] / "config.json").read_text())
        head |= {"git_commit": c["git_commit"], "command": f".venv/Scripts/python.exe -m mmuav_eval.ablation_six track --work {Path(fixed['work']).as_posix()} --run {r}",
                 "workers": c["workers"], "systems_on": ["DET", "OGAA", "ADFM", *c["entry"]["on"]], "systems_off": c["entry"]["off"],
                 "settings": "all other settings and thresholds as in the full model; the full list is in Motion_Re-ID_OFF/config.json under tracker.settings"}
        write_json(path, head)
    else:
        write_json(path, {**head, "folder_name_during_the_run": INFO[r][5], **{k: v for k, v in old.items() if k not in head and k != "folder_name_during_the_run"}})


def main():
    ap = argparse.ArgumentParser(prog="python -m mmuav_eval.ablation_six")
    ap.add_argument("action", choices=["fix", "reach", "track", "score"])
    for x in ("--base", "--out", "--work"):
        ap.add_argument(x, type=lambda p: Path(p).resolve())
    ap.add_argument("--run", choices=[r[0] for r in RUNS if r[5] is None])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seq", default="0335")
    ap.add_argument("--frames", type=int, default=500)
    ap.add_argument("--seqs", help="only these sequences, for a test")
    ap.add_argument("--notes")
    a = ap.parse_args()
    return {"fix": fix, "reach": reach, "track": track, "score": score}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
