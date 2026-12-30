"""Two more runs of MMA-SORT: OGAA OFF and ADFM OFF, switched off at inference, not retrained.

  python -m mmuav_eval.ablation_network check --base RUN --temp DIR --seqs 0335,0408,0281
  python -m mmuav_eval.ablation_network fix   --base RUN --work WORK --out DIR
  python -m mmuav_eval.ablation_network run   --work WORK --first 40 [--workers N]
  python -m mmuav_eval.ablation_network score --work WORK --out DIR --first 40|121 [--six DIR] [--notes FILE]

check: with both parts ON the detections and tracks must equal RUN; also the zero offsets, the
       shared backbone, and ADFM OFF beside the authors' own yolo_pafpn2_def_noFusion.py.
run:   new detections and, from them, new tracks with the authors' own MMA-SORT classes. A
       sequence is finished when all its files are saved; the same command continues a stopped run.
score: --first 121 also adds the two rows to ABLATION.md and ABLATION.csv. --six is a folder with
       those two files as they were with six runs. RUN is only read.
"""
import argparse
import csv
import json
import multiprocessing as mp
import queue
import sys
import time
import traceback
from pathlib import Path

import numpy as np

from .ablation import CAMERA, NAMES, count
from .ablation_six import INFO, SLUG, TRACK, change, git, sentence, title, verdict
from .common import CAMERAS, fixed_list, write_json
from .detect import detection_file, load_detections
from .run import expected_length, keep_labelled, track_file

LABEL = "switched off at inference, not retrained"
RUNS = {
    "OGAA_OFF": ("OGAA_OFF", "OGAA", "OGAA", LABEL, "Framework.png", None,
                 "Every alignment offset is zero in both cameras, so the features of the other camera are fused without being moved. ADFM stays ON."),
    "ADFM_OFF": ("ADFM_OFF", "ADFM", "ADFM", LABEL, "Framework.png", None,
                 "The learned fusion weights are not used. The features are added: x_rgb + aligned x_ir, and x_ir + aligned x_rgb. OGAA stays ON."),
}
INFO.update(RUNS)
WARNING = ("The weights were trained with both parts ON. The drop may therefore be larger than the real contribution of the part, "
           "and these rows are not the same as the rows of Table III in the paper.")


# ---------------------------------------------------------------- before the runs
def check(a):
    import torch

    from .adapters.mmasort import MmaSortAdapter
    from .network import SwitchDetector, SwitchFusion, no_offset, save
    from .sequences import images, load_sequence

    names, bad, d = a.seqs.split(","), 0, SwitchDetector()
    versions = ("full", *RUNS)

    def say(ok, text):
        nonlocal bad
        bad += not ok
        print(("OK     " if ok else "FAILED ") + text, flush=True)

    # real feature maps: what do the alignment and zero offsets do?
    seen = {}
    hooks = [f.register_forward_pre_hook(lambda m, x, n=n: seen.__setitem__(n, (m, *x))) for n, f in
             (("stride 32", d.net.Fusion0), ("stride 16", d.net.Fusion1), ("stride 8", d.net.Fusion2))]
    s = load_sequence(names[0])
    rgb, ir = list(images(s.frames["rgb"][:100], s.frames["ir"][:100]))[99]
    d.frame(rgb, ir, ["full"])
    for h in hooks:
        h.remove()
    for n, (m, x, y) in seen.items():
        with torch.no_grad():
            both = torch.cat([m.f.conv1(x), m.f.conv1(y)], dim=1)
            for cam, al, z in (("colour", m.f.align_for_rgb, x), ("thermal", m.f.align_for_ir, y)):
                o = al.offset_conv(both).abs()
                say(torch.equal(no_offset(al, z), z), f"zero offsets, {n}, {cam}, map {tuple(z.shape)}: the output is exactly the input. "
                    f"Convolution weight: {tuple(al.weight.shape)}, all equal to 1: {bool((al.weight == 1).all())}, trained: {isinstance(al.weight, torch.nn.Parameter)}. "
                    f"With OGAA ON the offsets are {o.mean().item():.3f} on average and at most {o.max().item():.3f} cells")

    # the authors' own network without ADFM, with the same weights
    from yolox.models import YOLOX2
    from yolox.models.yolo_pafpn2_def_noFusion import YOLOPAFPN2
    ref = YOLOX2(YOLOPAFPN2(d.exp.depth, d.exp.width, in_channels=[256, 512, 1024]), *_heads(d.exp))
    for m in ref.modules():
        if isinstance(m, torch.nn.BatchNorm2d):
            m.eps, m.momentum = 1e-3, 0.03
    from . import authors
    _, args = authors.settings()
    miss = ref.load_state_dict(torch.load(args.ckpt, map_location="cpu")["model"], strict=False)
    say(not miss.missing_keys and all("AdaptiveFusion" in k for k in miss.unexpected_keys),
        f"the authors' network without ADFM takes all weights; not used: {len(miss.unexpected_keys)} values, all of the learned fusion")
    ref.to(args.device).eval()
    if args.fuse:
        ref = d.mod.fuse_model(ref)

    tool, diff = MmaSortAdapter(), {}
    for name in names:
        s = load_sequence(name)
        shared, alone, theirs = ({v: [] for v in versions} for _ in range(3))
        for i, (rgb, ir) in enumerate(images(s.frames["rgb"], s.frames["ir"])):
            for v, r in d.frame(rgb, ir, versions).items():
                shared[v].append(r)
            for v, r in d.frame(rgb, ir, versions, share=False).items():
                alone[v].append(r)
            mine, d.predictor.model = d.predictor.model, ref
            o = d.predictor.inference(rgb, ir, d.timer)
            d.predictor.model = mine
            theirs["ADFM_OFF"].append((d.boxes(o[0], o[2]), d.boxes(o[1], o[3])))
        same = lambda p, q, k: len(p) == len(q) and all(np.array_equal(x[k], y[k]) for x, y in zip(p, q))
        for k, c in enumerate(CAMERAS):
            old = load_detections(detection_file(a.base, name, c))
            say(len(old) == s.length and all(np.array_equal(np.float32(x[k]), y) for x, y in zip(shared["full"], old)),
                f"{name} {c}: both parts ON, {s.length} frames, {sum(map(len, old))} boxes: identical to the existing detections")
            for v in versions:
                say(same(shared[v], alone[v], k), f"{name} {c}: {v} with the shared backbone is identical to {v} calculated separately")
            say(same(shared["ADFM_OFF"], theirs["ADFM_OFF"], k), f"{name} {c}: ADFM_OFF is identical to the authors' own network without ADFM")
            for v in RUNS:
                n = sum(not np.array_equal(x[k], y[k]) for x, y in zip(shared[v], shared["full"]))
                diff[v, c] = diff.get((v, c), 0) + n
                say(n > 0, f"{name} {c}: {v} changes the detections in {n} of {s.length} frames; boxes {sum(len(x[k]) for x in shared['full'])} -> {sum(len(x[k]) for x in shared[v])}")
        save(a.temp, name, shared["full"])
        for c in CAMERAS:
            tool.run_sequence(s, load_detections(detection_file(a.temp, name, c)), c, track_file(a.temp, "full", c, name))
            keep_labelled(a.temp, "full", c, name)
            for kind in ("tracks_full", "tracks_scored"):
                x, y = (track_file(o, t, c, name, kind).read_bytes() for o, t in ((a.temp, "full"), (a.base, SLUG)))
                say(x == y, f"{name} {c}: both parts ON, {kind}, {len(y.splitlines())} rows: byte-identical to the existing full model")
    print("ALL OK" if not bad else f"{bad} CHECKS FAILED")
    return bool(bad)


def _heads(exp):
    from yolox.models import YOLOXHead
    return [YOLOXHead(exp.num_classes, exp.width, in_channels=[256, 512, 1024]) for _ in range(2)]


def fix(a):
    if git("status", "--porcelain", "--", "mmuav_eval", "repo"):
        raise SystemExit("STOP: the code has changes that are not committed")
    from .adapters.mmasort import MmaSortAdapter

    now, commit, tool = time.strftime("%Y-%m-%d %H:%M:%S"), git("rev-parse", "HEAD"), MmaSortAdapter().describe()
    for r, v in RUNS.items():
        write_json(a.work / r / "config.json", {
            "run": r, "title": title(r), "switched_off": v[2], "meaning": v[6], "label": LABEL, "warning": WARNING, "fixed_at": now, "git_commit": commit,
            "command": f".venv/Scripts/python.exe -m mmuav_eval.ablation_network run --work {a.work.as_posix()} --first 121", "workers": a.workers,
            "systems_on": [s for s in ("DET", "OGAA", "ADFM", "KF", "AREID", "MREID", "A1", "A2", "A3", "TB") if s != r[:4]], "systems_off": [r[:4]],
            "detections": "new, made for this run with the same weights", "tracker": tool, "full_model": str(a.base / SLUG), "sequences": fixed_list(121)})
    write_json(a.out / "runs_OGAA_ADFM.json", {"fixed_at": now, "note": f"Two runs added to the six; {LABEL}. Fixed before any score of them was calculated. Every result is reported.",
                                               "git_commit": commit, "full_model": str(a.base / SLUG), "work": str(a.work), "runs": list(RUNS)})
    print(f"fixed: {', '.join(RUNS)} at commit {commit[:7]}")
    return 0


# ---------------------------------------------------------------- the runs
def finished(work, name):
    """All files of both runs exist. Every file gets its name only when it is complete."""
    return all(p.exists() for r in RUNS for c in CAMERAS for p in (
        detection_file(work / r, name, c), track_file(work / r, TRACK, c, name), track_file(work / r, TRACK, c, name, "tracks_scored"), work / r / "done" / f"{name}.json"))


def _worker(work, jobs, events):
    from .adapters.mmasort import MmaSortAdapter
    from .network import SwitchDetector, save
    from .sequences import images, load_sequence

    try:
        d = tool = None
        while (name := jobs.get()) is not None:
            try:
                d, tool = d or SwitchDetector(), tool or MmaSortAdapter()
                s, start, found = load_sequence(name), time.time(), {r: [] for r in RUNS}
                for n, (rgb, ir) in enumerate(images(s.frames["rgb"], s.frames["ir"]), 1):
                    for r, boxes in d.frame(rgb, ir, tuple(RUNS)).items():
                        found[r].append(boxes)
                    if n % 50 == 0:
                        events.put(("frames", name, n))
                if not s.length == expected_length(name) == len(found["OGAA_OFF"]):
                    raise RuntimeError(f"{name}: {s.length} images, the toolkit says {expected_length(name)}")
                sec = round(time.time() - start, 1)
                for r in RUNS:
                    save(work / r, name, found[r])
                    info = {"frames": s.length, "detection_seconds_both_runs": sec}
                    for k, c in enumerate(CAMERAS):
                        t = tool.run_sequence(s, load_detections(detection_file(work / r, name, c)), c, track_file(work / r, TRACK, c, name))
                        keep_labelled(work / r, TRACK, c, name)
                        info[c] = {"boxes": sum(len(f[k]) for f in found[r]), "track_rows": t.rows, "tracking_seconds": t.seconds}
                    write_json(work / r / "done" / f"{name}.json", {**info, "time": time.strftime("%Y-%m-%d %H:%M:%S")})
                events.put(("done", name, s.length))
            except Exception:
                events.put(("failed", name, traceback.format_exc()))
    finally:
        events.put(("exit", None, None))


def run(a):
    return run_names(fixed_list(a.first), a.work, a.workers)


def run_names(names, work, workers, on_done=None):
    """Both runs on these sequences. on_done(name) is called after each finished one. Returns the unfinished ones."""
    length = {n: expected_length(n) for n in names}
    todo = [n for n in names if not finished(work, n)]
    ready = sum(length[n] for n in names if finished(work, n))
    total, need = sum(length.values()), sum(length[n] for n in todo)
    print(f"{len(names) - len(todo)} of {len(names)} sequences are already finished", flush=True)
    if not todo:
        return []
    ctx = mp.get_context("spawn")
    jobs, events, k = ctx.Queue(), ctx.Queue(), min(workers, len(todo))
    for n in todo + [None] * k:
        jobs.put(n)
    procs = [ctx.Process(target=_worker, args=(work, jobs, events)) for _ in range(k)]
    for p in procs:
        p.start()
    start, part, whole, alive, failures, last, shown = time.time(), {}, 0, k, [], 0, 0
    while alive:
        try:
            what, name, info = events.get(timeout=5)
        except queue.Empty:
            what = None
            if not any(p.is_alive() for p in procs) and events.empty():
                break
        if what == "frames":
            part[name] = info
        elif what in ("done", "failed"):
            part.pop(name, None)
            if what == "done":
                whole += info
                print(f"{time.strftime('%H:%M:%S')} {name} finished, {info} frames", flush=True)
                if on_done:
                    on_done(name)
            else:
                failures.append(name)
                print(f"FAILED {name}\n{info}", flush=True)
        elif what == "exit":
            alive -= 1
        if what == "done" or time.time() - last > 5:
            last, now = time.time(), whole + sum(part.values())
            speed = now / (last - start)
            if 10 * now // max(need, 1) > shown and speed:
                shown = 10 * now // need
                print(f"OGAA OFF and ADFM OFF: {10 * shown}%, about {(need - now) / speed / 60:.0f} min left", flush=True)
            write_json(work / "progress_OGAA_ADFM.json", {
                "done": ready + now, "total": total, "percent": round(100 * (ready + now) / total, 1), "frames_per_second": round(speed, 1),
                "seconds_left": round((total - ready - now) / speed) if speed else None, "stage_seconds_left": round((need - now) / speed) if speed else None,
                "sequences_done": sum(finished(work, n) for n in names), "sequences": len(names), "failures": failures, "time": time.strftime("%Y-%m-%d %H:%M:%S")})
    for p in procs:
        p.join()
    left = [n for n in names if not finished(work, n)]
    print(f"{whole} frames in {time.time() - start:.0f} s ({whole / (time.time() - start):.1f} per second), unfinished: {left or 'none'}", flush=True)
    return left


# ---------------------------------------------------------------- scores
def score(a):
    from .events import boxes_by_frame, label_file, match_sequence
    from .score import FIELDS, combine, evaluate, flat
    from .tables import text, write_csv

    names, final = fixed_list(a.first), a.first == 121
    base = Path(json.loads((a.out / "runs_OGAA_ADFM.json").read_text())["full_model"]).parent
    missing = [n for n in names if not finished(a.work, n)]
    if missing:
        sys.exit(f"STOP: {len(missing)} sequences are not finished, for example {missing[0]}. Nothing was scored.")
    lines = [f"Files that differ from the full model, {len(names)} sequences, counted for each camera on its own"]
    for r in RUNS:
        for c in CAMERAS:
            t = sum(track_file(a.work / r, TRACK, c, s).read_bytes() != track_file(base, SLUG, c, s).read_bytes() for s in names)
            d, frames, new, old = 0, 0, 0, 0
            for s in names:
                x, y = load_detections(detection_file(a.work / r, s, c)), load_detections(detection_file(base, s, c))
                if not len(x) == len(y) == expected_length(s):
                    sys.exit(f"STOP: {r} {s} {c}: {len(x)} frames of detections, {expected_length(s)} expected")
                n = sum(not np.array_equal(p, q) for p, q in zip(x, y))
                d, frames, new, old = d + (n > 0), frames + n, new + sum(map(len, x)), old + sum(map(len, y))
            lines.append(f"{'OK     ' if t and d else 'WARNING'} {r}, {CAMERA[c].lower()}: detections {d} of {len(names)} ({frames} frames; boxes {old} -> {new}), tracks {t} of {len(names)}")
    print("\n".join(lines))
    if any(x.startswith("WARNING") for x in lines):
        sys.exit("STOP: nothing was scored. A switch did not change anything.")

    jobs = {("full", c): (str(base), SLUG, f"tracks_scored/{c}", c) for c in CAMERAS}
    jobs |= {(r, c): (str(a.work / r), TRACK, f"tracks_scored/{c}", c) for r in RUNS for c in CAMERAS}
    raw = evaluate(jobs, names, workers=a.workers, chunk=5)
    total = {k: flat(combine(raw[k], names)) for k in jobs}
    single = {k: {s: flat(raw[k][s]) for s in names} for k in jobs}
    old = json.loads((base / "comparison" / "all_scores.json").read_text())
    for c in CAMERAS:
        want = old[f"{SLUG}_{c}"]
        if any(want["per_sequence"][s] != single["full", c][s] for s in names) or (final and want["total"] != total["full", c]):
            sys.exit(f"STOP: scoring the full model again does not give the existing result ({c})")
    print("Scores of the full model, calculated again: equal to the existing result")

    which = "All 121 test sequences" if final else "PARTIAL, 40 OF 121: only the first 40 sequences of the fixed list"
    label, bad = {f: NAMES.get(f, f) for f in FIELDS}, 0
    for r in RUNS:
        folder, rows = a.out / r, []
        write_csv(folder / "summary.csv", ["camera", "sequences", *FIELDS], [[c, len(names) if final else "partial, 40 of 121", *(text(f, total[r, c][f]) for f in FIELDS)] for c in CAMERAS])
        write_csv(folder / "per_sequence.csv", ["camera", "sequence", "frames", *FIELDS],
                  [[c, s, expected_length(s), *(text(f, single[r, c][s][f]) for f in FIELDS)] for c in CAMERAS for s in names])
        if final:
            for c in CAMERAS:
                for s in names:
                    ev = match_sequence(boxes_by_frame(label_file(c, s), labels=True), boxes_by_frame(track_file(a.work / r, TRACK, c, s, "tracks_scored")))[1]
                    bad += sum(e["event"] == "ID SWITCH" for e in ev) != single[r, c][s]["IDSW"]
                    rows += [[c, s, e["frame"], r, e["event"], e["gt"], e["old"], e["new"], *e["box"]] for e in ev]
            write_csv(a.work / r / TRACK / "all_events.csv", ["camera", "sequence", "frame", "tracker", "event", "label_id", "old_id", "new_id", "x", "y", "w", "h"], rows)
        c0 = json.loads((a.work / r / "config.json").read_text())
        write_json(folder / "config.json", {**{k: v for k, v in c0.items() if k not in ("tracker", "sequences")}, "OFF in RGB": "yes", "OFF in IR": "yes",
                                            "shown_by": "checks/ogaa_adfm_off.txt", "tracks_detections_and_logs": str(a.work / r)})
        md = [f"# {title(r)}", "", INFO[r][6], "", f"**{LABEL[0].upper()}{LABEL[1:]}.** {WARNING}", "",
              f"Compared with the full model of MMA-SORT. {which}, new detections from the same weights, the same tracker and the same scoring. Our own run.",
              "HOTA, DetA, AssA, MOTA and IDF1 are in percent, and higher is better. For ID switches, false alarms and misses, lower is better.", ""]
        for c in CAMERAS:
            b, w, e = count(single, r, c, names)
            md += [f"## {CAMERA[c]}" + ("" if final else " (partial, 40 of 121)"), "", "| Score | Full model | This run | Change | |", "| --- | ---: | ---: | ---: | --- |"]
            md += [f"| {label[f]} | {text(f, total['full', c][f])} | {text(f, total[r, c][f])} | {change(f, total[r, c][f], total['full', c][f])} | "
                   f"{verdict(f, total[r, c][f], total['full', c][f])} |" for f in FIELDS]
            md += ["", f"HOTA in the single sequences: better in {b}, worse in {w}, the same in {e}.", ""]
        (folder / "SCORES.md").write_text("\n".join(md), encoding="utf-8")
        print("\n".join(md))
    if not final:
        return 0
    if bad:
        sys.exit(f"STOP: the ID switches of {bad} sequences differ from the toolkit")
    print("ID switches in the events files equal the toolkit in every sequence")
    proof = a.out / "checks" / "ogaa_adfm_off.txt"
    proof.write_text(Path(a.check).read_text(encoding="utf-8").rstrip() + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    write_json(a.out / "scores_OGAA_ADFM.json", {f"{r}_{c}": {"total": total[r, c], "per_sequence": single[r, c]} for r in RUNS for c in CAMERAS})
    report(a, total, single, names, FIELDS, text, write_csv)
    return 0


def report(a, total, single, names, FIELDS, text, write_csv):
    """Adds the two runs to the tables of the six. The existing rows are not changed."""
    def put(old, new):
        nonlocal md
        if md.count(old) != 1:
            sys.exit(f"STOP: ABLATION.md does not have this text once: {old[:60]}")
        md = md.replace(old, new)

    md = (a.six / "ABLATION.md").read_text(encoding="utf-8")
    put("Six runs. Each run switches off one system, in both the RGB and the IR branch, and everything else stays ON.\nAll rows are our own runs on the same saved detections, with the same scoring.",
        "Eight runs. Each run switches off one system, in both the RGB and the IR branch, and everything else stays ON.\n"
        "All rows are our own runs with the same scoring. The first six use the same saved detections as the full model. OGAA OFF and ADFM OFF change the detector, so they have new detections from the same weights.")
    fixed = json.loads((a.out / "runs_OGAA_ADFM.json").read_text())["fixed_at"]
    put("The list of runs was fixed on", f"OGAA OFF and ADFM OFF were added later and fixed on {fixed}, also before any score of them was calculated.\nThe list of the first six runs was fixed on")
    put("\n\n## Colour\n", f"\n- **OGAA OFF and ADFM OFF: {LABEL}.** {WARNING}\n\n## Colour\n")
    with open(a.six / "ABLATION.csv", newline="") as f:
        table = list(csv.reader(f))
    for c in CAMERAS:
        rows, said = [], []
        for r in RUNS:
            n, o, k = total[r, c], total["full", c], count(single, r, c, names)
            rows.append(f"| {title(r)} | " + " | ".join(f"{text(f, n[f])} ({change(f, n[f], o[f])})" for f in FIELDS) + f" | {k[0]} / {k[1]} / {k[2]} |")
            said.append(sentence(r, n, o, text).replace(f"**{INFO[r][2]} OFF**", f"**{title(r)}**"))
            at = max(i for i, x in enumerate(table) if x[0] == c) + 1
            table.insert(at, [c, f"{INFO[r][2]} OFF", LABEL, *(x for f in FIELDS for x in (text(f, n[f]), change(f, n[f], o[f]))), *map(str, k)])
        head, tail = md.split(f"\n## {CAMERA[c]}\n", 1)
        part, sep, rest = tail.partition("\n## ")
        for start, new in (("| Association3 OFF", rows), ("- **Association3 OFF**", said)):
            line = next(x for x in part.split("\n") if x.startswith(start))
            part = part.replace(line, "\n".join([line, *new]))
        md = f"{head}\n## {CAMERA[c]}\n{part}{sep}{rest}"
    put("| Association3 | MMA-SORT.png |", "| Association3 | MMA-SORT.png |\n| OGAA | Framework.png |\n| ADFM | Framework.png |")
    if a.notes:
        put("## OGAA and ADFM\n", Path(a.notes).read_text(encoding="utf-8").rstrip() + "\n\n## OGAA and ADFM in the paper\n")
    else:
        put("## OGAA and ADFM\n", "## OGAA and ADFM in the paper\n")
    put("OGAA and ADFM are parts of the detector network. They cannot be switched off without training a new detector, so we did not run them.",
        f"These rows are not the same as our OGAA OFF and ADFM OFF. The rows of the paper are steps of a system that is built up part by part. In our two runs the part is {LABEL}.")
    (a.out / "ABLATION.md").write_text(md, encoding="utf-8")
    write_csv(a.out / "ABLATION.csv", table[0], table[1:])


def main():
    ap = argparse.ArgumentParser(prog="python -m mmuav_eval.ablation_network")
    ap.add_argument("action", choices=["check", "fix", "run", "score"])
    for x in ("--base", "--out", "--work", "--temp", "--six", "--notes", "--check"):
        ap.add_argument(x, type=lambda p: Path(p).resolve())
    ap.add_argument("--first", type=int, choices=[40, 121], default=121)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--seqs", default="0335,0408,0281")
    a = ap.parse_args()
    return bool({"check": check, "fix": fix, "run": run, "score": score}[a.action](a))


if __name__ == "__main__":
    sys.exit(main())
