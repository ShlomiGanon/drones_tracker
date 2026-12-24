"""MMA-SORT with one system switched off per run, on the saved detections of a finished run.

  python -m mmuav_eval.ablation same  --base RUN --temp DIR --seqs 0335,0408,0281
  python -m mmuav_eval.ablation time  --base RUN --temp DIR --seqs 0335
  python -m mmuav_eval.ablation plan  --base RUN --out DIR [--workers N]
  python -m mmuav_eval.ablation track --out DIR --run 1_MREID_OFF
  python -m mmuav_eval.ablation score --out DIR [--notes FILE]

same: with every system on, the switchable copy must give the same files as the run RUN.
plan: writes the list of runs and every config.json, before anything is tracked or scored.
RUN is only read.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from .common import CAMERAS, ROOT, fixed_list, write_json
from .mmasort.systems import LOCKED, SWITCHES, SYSTEMS, resolve
from .run import expected_length, run_stage, track_file

RUNS = (    # folder, switched off by request, text
    ("1_MREID_OFF", "MREID", "MREID OFF", "no motion cue from the event camera"),
    ("2_A2_OFF", "A2", "A2 OFF", "no stage 2, which re-links lost tracks by appearance"),
    ("3_AREID_OFF", "AREID", "appearance OFF (stage 2 also OFF)", "no appearance matching anywhere"),
)
NAMES = {"IDSW": "ID switches", "FP": "False alarms", "FN": "Misses"}
PAPER_ROWS = (   # Table III of arXiv 2511.18344v3: MOTA, HOTA, IDF1, ID switches for RGB and for IR
    ("DualYOLOX + BoT-SORT", (59.97, 43.66, 50.78, 989), (77.69, 52.93, 58.21, 995)),
    ("+ Deformable Align (OGAA)", (60.77, 43.95, 50.51, 1024), (77.67, 53.50, 58.12, 1024)),
    ("+ Adaptive Weight Fusion (ADFM)", (60.89, 44.05, 50.65, 1020), (77.75, 53.76, 58.37, 966)),
)
PAPER_NO_EVENT = {"rgb": {"MOTA": 62.97, "HOTA": 56.07, "IDF1": 74.65, "IDSW": 163}, "ir": {"MOTA": 79.41, "HOTA": 66.38, "IDF1": 83.44, "IDSW": 144}}
PAPER_FULL = {"rgb": {"MOTA": 63.26, "HOTA": 56.15, "IDF1": 74.92, "IDSW": 159}, "ir": {"MOTA": 79.48, "HOTA": 66.57, "IDF1": 83.75, "IDSW": 131}}
CAMERA = {"rgb": "Colour", "ir": "Thermal"}


def entry(slug, off, base, text=""):
    on = resolve([s for s in SWITCHES if s != off])[0]
    return {"slug": slug, "display_name": f"MMA-SORT, {text or 'every system ON'}", "adapter": "mmuav_eval.adapters.switchable:SwitchableAdapter",
            "on": list(on), "off": [s for s in SWITCHES if s not in on], "detections_from": str(base)}


def all_entries(base):
    return {slug: entry(slug, off, base, text) for slug, off, text, _ in RUNS}


# ---------------------------------------------------------------- before the runs
def same(a):
    names, bad = a.seqs.split(","), 0
    if not run_stage("track", a.temp, names, len(names) * 2, slug="ALL_ON", entry=entry("ALL_ON", None, a.base)):
        return 1
    for c in CAMERAS:
        for s in names:
            for kind in ("tracks_full", "tracks_scored"):
                x, y = (track_file(o, t, c, s, kind).read_bytes() for o, t in ((a.temp, "ALL_ON"), (a.base, "mmasort")))
                bad += x != y
                print(f"{c} {s} {kind}: {len(y.splitlines())} rows, byte-identical to the existing MMA-SORT result: {x == y}")
    print("ALL IDENTICAL" if not bad else f"{bad} FILES DIFFER")
    return bool(bad)


def timing(a):
    names, whole = a.seqs.split(","), sum(expected_length(s) for s in fixed_list(121))
    done, total = sum(expected_length(s) for s in names), 0
    for slug, e in all_entries(a.base).items():
        if not run_stage("track", a.temp, names, 1, slug=slug, entry=e):
            return 1
        log = json.loads((a.temp / slug / "logs" / "run_log.json").read_text())
        sec = sum(v["seconds"] for v in log.values())
        total += sec * whole / done
        print(f"{slug}: {sec:.1f} s for {done} frames in both cameras with one process, so {sec * whole / done / 60:.0f} min for all 121")
    print(f"three runs with one process: {total / 60:.0f} min")
    return 0


def plan(a):
    from .adapters.switchable import SwitchableAdapter
    from .detect import detection_file
    from . import authors

    names, git = fixed_list(121), lambda *x: subprocess.run(["git", "-C", str(ROOT), *x], capture_output=True, text=True, check=True).stdout.strip()
    if git("status", "--porcelain", "--", "mmuav_eval", "repo"):
        raise SystemExit("STOP: the code has changes that are not committed")
    if (a.out / "runs.json").exists():
        raise SystemExit("STOP: the list of runs is already fixed")
    det = {f"{s}_{c}": authors.sha256(detection_file(a.base, s, c)) for s in names for c in CAMERAS}
    now, commit = time.strftime("%Y-%m-%d %H:%M:%S"), git("rev-parse", "HEAD")
    text, base_config = {s[0]: s[1] for s in SYSTEMS}, json.loads((a.base / "config.json").read_text())
    for slug, off, title, what in RUNS:
        e = entry(slug, off, a.base, title)
        write_json(a.out / slug / "config.json", {
            "run": slug, "title": title, "meaning": what, "fixed_at": now, "note": "Fixed before any score of the ablation was calculated",
            "systems_off": {s: text[s] for s in e["off"]}, "systems_on": {s: text[s] for s in LOCKED + tuple(e["on"])},
            "git_commit": commit,
            "commands": {"track": f"{a.command} track --out {a.out.as_posix()} --run {slug}", "score": f"{a.command} score --out {a.out.as_posix()}"},
            "workers": a.workers, "tracker": SwitchableAdapter(e).describe(), "entry": e,
            "settings_note": "tracker.settings is the authors' argument list, unchanged. Only the systems in systems_off differ from the full model"
                             + ("; use_event_3 is set to False by the switch." if off == "MREID" else "."),
            "detections_from": str(a.base), "detections_sha256": det, "sequences": names,
            "gpu": base_config["gpu"], "versions": base_config["versions"]})
    write_json(a.out / "runs.json", {"fixed_at": now, "note": "The complete list of runs, fixed before any score was calculated. Every result is reported.",
                                     "git_commit": commit, "full_model": str(a.base / "mmasort"), "workers": a.workers,
                                     "runs": [{"folder": s, "switched_off": o, "title": t} for s, o, t, _ in RUNS]})
    print(f"fixed: {', '.join(r[0] for r in RUNS)} at commit {commit[:7]}")
    return 0


def track(a):
    e = json.loads((a.out / a.run / "config.json").read_text())
    return 0 if run_stage("track", a.out, e["sequences"], e["workers"], slug=a.run, entry=e["entry"]) else 1


# ---------------------------------------------------------------- after the runs
def change(field, new, old):
    d = new - old
    return f"{d:+d}" if field in NAMES else f"{d:+.2f}"


def score(a):
    from .events import boxes_by_frame, label_file, match_sequence
    from .score import FIELDS, combine, evaluate, flat
    from .tables import text, write_csv

    fixed = json.loads((a.out / "runs.json").read_text())
    base = Path(fixed["full_model"]).parent
    names, runs = fixed_list(121), [r["folder"] for r in fixed["runs"]]
    missing = [(r, c, s) for r in runs for c in CAMERAS for s in names for k in ("tracks_full", "tracks_scored") if not track_file(a.out, r, c, s, k).exists()]
    if missing:
        sys.exit(f"STOP: {len(missing)} track files are missing, for example {missing[0]}. Nothing was scored.")
    jobs = {(r, c): (str(a.out), r, f"tracks_scored/{c}", c) for r in runs for c in CAMERAS}
    jobs |= {("full", c): (str(base), "mmasort", f"tracks_scored/{c}", c) for c in CAMERAS}
    raw = evaluate(jobs, names, workers=12, chunk=5)
    total = {k: flat(combine(raw[k], names)) for k in jobs}
    single = {k: {s: flat(raw[k][s]) for s in names} for k in jobs}
    old = json.loads((base / "comparison" / "all_scores.json").read_text())
    for c in CAMERAS:
        if old[f"mmasort_{c}"] != {"total": total["full", c], "per_sequence": single["full", c]}:
            sys.exit(f"STOP: scoring the full model again does not give the existing result ({c})")
    print("full model scored again: equal to the existing result, in total and in every sequence")

    head = ["camera", "sequence", "frame", "tracker", "event", "label_id", "old_id", "new_id", "x", "y", "w", "h"]
    info, bad = {r[0]: r for r in RUNS}, 0
    for r in runs:
        folder, rows = a.out / r, []
        write_csv(folder / "metrics" / "summary.csv", ["camera", "sequences", *FIELDS],
                  [[c, len(names), *(text(f, total[r, c][f]) for f in FIELDS)] for c in CAMERAS])
        write_csv(folder / "metrics" / "per_sequence.csv", ["camera", "sequence", "frames", *FIELDS],
                  [[c, s, expected_length(s), *(text(f, single[r, c][s][f]) for f in FIELDS)] for c in CAMERAS for s in names])
        for c in CAMERAS:
            for s in names:
                ev = match_sequence(boxes_by_frame(label_file(c, s), labels=True), boxes_by_frame(track_file(a.out, r, c, s, "tracks_scored")))[1]
                bad += sum(e["event"] == "ID SWITCH" for e in ev) != single[r, c][s]["IDSW"]
                rows += [[c, s, e["frame"], r, e["event"], e["gt"], e["old"], e["new"], *e["box"]] for e in ev]
        write_csv(folder / "all_events.csv", head, rows)
        md = [f"# {info[r][2]}", "", f"MMA-SORT with one system switched off: {info[r][3]}. All 121 test sequences, our own run on the same saved detections.",
              "HOTA to IDF1 in percent (higher is better). ID switches, false alarms and misses: lower is better.", ""]
        for c in CAMERAS:
            md += [f"## {CAMERA[c]}", "", "| Score | Full model | This run | Change |", "| --- | ---: | ---: | ---: |"]
            md += [f"| {NAMES.get(f, f)} | {text(f, total['full', c][f])} | {text(f, total[r, c][f])} | {change(f, total[r, c][f], total['full', c][f])} |" for f in FIELDS]
            md += ["", wins(single, r, c, names), ""]
        (folder / "SCORES.md").write_text("\n".join(md), encoding="utf-8")
    if bad:
        sys.exit(f"STOP: the ID switches of {bad} sequences differ from the toolkit")
    print("ID switches in the events files equal the toolkit in every sequence")

    cols = [NAMES.get(f, f) for f in FIELDS]
    md = ["# Ablation of MMA-SORT, 121 test sequences", "",
          f"Our own runs. The list of runs was fixed on {fixed['fixed_at']}, before any score was calculated; every result is shown as it is.",
          "One system is switched off per run and everything else stays ON. All rows use the same saved detections and the same scoring.",
          "The full model is the existing result; it was not run again.", "",
          "HOTA to IDF1 in percent (higher is better). ID switches, false alarms and misses: lower is better. In brackets: the change from the full model.", ""]
    for c in CAMERAS:
        md += [f"## {CAMERA[c]}", "", "| Run | " + " | ".join(cols) + " | HOTA better / worse / equal (sequences) |", "| --- |" + " ---: |" * (len(cols) + 1)]
        md.append("| Full model | " + " | ".join(text(f, total["full", c][f]) for f in FIELDS) + " | |")
        for r in runs:
            b, w, e = count(single, r, c, names)
            md.append(f"| {info[r][2]} | " + " | ".join(f"{text(f, total[r, c][f])} ({change(f, total[r, c][f], total['full', c][f])})" for f in FIELDS) + f" | {b} / {w} / {e} |")
        md.append("")
    md += ["## MREID OFF beside the paper", "",
           'Paper: Table III, row "+MMA-SORT (without Event)", published by the authors. "With event" is the paper\'s last row and our full model.', "",
           "| Camera | Score | Paper, without event | Our MREID OFF | Difference | Paper, effect of the event cue | Our effect of the event cue |", "| --- | --- |" + " ---: |" * 5]
    for c in CAMERAS:
        for f in ("HOTA", "MOTA", "IDF1", "IDSW"):
            p, q, o, u = PAPER_NO_EVENT[c][f], PAPER_FULL[c][f], total["1_MREID_OFF", c][f], total["full", c][f]
            md.append(f"| {CAMERA[c]} | {NAMES.get(f, f)} | {text(f, p)} | {text(f, o)} | {change(f, o, p)} | {change(f, q, p)} | {change(f, u, o)} |")
    md += ["", *(Path(a.notes).read_text(encoding="utf-8").rstrip().split("\n") if a.notes else []), "",
           "## OGAA and ADFM", "", "**Published by the authors, not our run** (arXiv 2511.18344v3, Table III, deformable-convolution variant).", "",
           "OGAA and ADFM are parts of the detector network. They cannot be switched off without training a new detector, so we have no run without them.", "",
           "| Step in the paper | Colour HOTA | Colour MOTA | Colour IDF1 | Colour ID switches | Thermal HOTA | Thermal MOTA | Thermal IDF1 | Thermal ID switches |", "| --- |" + " ---: |" * 8]
    for n, x, y in PAPER_ROWS:
        md.append(f"| {n} | " + " | ".join(f"{v[1]:.2f} | {v[0]:.2f} | {v[2]:.2f} | {v[3]}" for v in (x, y)) + " |")
    md += ["", "In these three rows the paper tracks with BoT-SORT without an appearance model, not with MMA-SORT.", "",
           "**The two tables are not directly comparable.** The paper starts with a simple system and adds parts step by step. We start with the full system and remove one part at a time. "
           "The same part can therefore show a different effect in the two tables.", ""]
    (a.out / "ABLATION.md").write_text("\n".join(md), encoding="utf-8")
    write_json(a.out / "all_scores.json", {f"{r}_{c}": {"total": total[r, c], "per_sequence": single[r, c]} for r, c in jobs})
    print("\n".join(md))
    return 0


def count(single, r, c, names):
    d = [single[r, c][s]["HOTA"] - single["full", c][s]["HOTA"] for s in names]
    b, w = sum(x > 1e-9 for x in d), sum(x < -1e-9 for x in d)
    return b, w, len(d) - b - w


def wins(single, r, c, names):
    b, w, e = count(single, r, c, names)
    return f"HOTA compared with the full model: better in {b} sequences, worse in {w}, equal in {e}."


def main():
    ap = argparse.ArgumentParser(prog="python -m mmuav_eval.ablation")
    ap.add_argument("action", choices=["same", "time", "plan", "track", "score"])
    for x in ("--base", "--out", "--temp"):
        ap.add_argument(x, type=lambda p: Path(p).resolve())
    ap.add_argument("--seqs", default="")
    ap.add_argument("--run", choices=[r[0] for r in RUNS])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--notes")
    a = ap.parse_args()
    a.command = ".venv/Scripts/python.exe -m mmuav_eval.ablation"
    return {"same": same, "time": timing, "plan": plan, "track": track, "score": score}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
