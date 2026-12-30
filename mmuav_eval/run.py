"""Run the detection pass and the tracker passes over a list of sequences.

One output file per sequence and camera. Finished files are skipped, so the same
command continues after an interruption.
"""
import importlib
import json
import multiprocessing as mp
import time
import traceback
from pathlib import Path

from .common import CAMERAS, LABEL_STEP, PKG, toolkit_dir, write_json
from .detect import detection_file, load_detections


def competitors():
    return {e["slug"]: e for e in json.loads((PKG / "configs" / "competitors.json").read_text())}


def make_adapter(slug, entry=None):
    if slug == "mmasort":
        from .adapters.mmasort import MmaSortAdapter
        return MmaSortAdapter()
    entry = entry or competitors()[slug]
    module, cls = entry["adapter"].split(":")
    return getattr(importlib.import_module(module), cls)(entry)


def expected_length(name):
    ini = toolkit_dir() / "data" / "gt" / "MMMUAV" / "MMMUAVrgb-test" / name / "seqinfo.ini"
    return int(next(x for x in ini.read_text().split() if x.startswith("seqLength=")).split("=")[1])


def track_file(out, slug, camera, name, kind="tracks_full"):
    return Path(out) / slug / kind / camera / f"{name}.txt"


def _worker(kind, slug, entry, out, jobs, events):
    from .sequences import load_sequence

    def frames(key, n):
        events.put(("frames", key, n))

    try:
        tool = None
        while (job := jobs.get()) is not None:
            name, camera = job
            key = name if camera is None else f"{name}_{camera}"
            try:
                if tool is None:
                    if kind == "detect":
                        from .detect import Detector
                        tool = Detector()
                    else:
                        tool = make_adapter(slug, entry)
                if kind == "detect":
                    info = tool.run(name, out, frames)
                else:
                    det = load_detections(detection_file(Path((entry or {}).get("detections_from") or out), name, camera))
                    r = tool.run_sequence(load_sequence(name), det, camera, track_file(out, slug, camera, name), frames)
                    info = {"frames": r.frames, "seconds": r.seconds, "rows": r.rows}
                    keep_labelled(out, slug, camera, name)
                events.put(("done", key, info))
            except Exception:
                events.put(("failed", key, traceback.format_exc()))
    finally:
        events.put(("exit", None, None))


def keep_labelled(out, slug, camera, name):
    """The authors score only frames 1, 21, 41, ... because labels exist only there."""
    dst = track_file(out, slug, camera, name, "tracks_scored")
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(track_file(out, slug, camera, name)) as f:
        rows = [r for r in f if int(r.split(",", 1)[0]) % LABEL_STEP == 1]
    dst.write_text("".join(rows), encoding="ascii", newline="\n")


def run_stage(kind, out, names, workers, slug=None, entry=None):
    """kind is 'detect' or 'track'. Returns True when every sequence is finished."""
    out = Path(out)
    stage = "detection" if kind == "detect" else slug
    log_file = out / ("logs" if kind == "detect" else f"{slug}/logs") / "run_log.json"
    log = json.loads(log_file.read_text()) if log_file.exists() else {}
    cams = (None,) if kind == "detect" else CAMERAS
    length = {n: expected_length(n) for n in names}

    def finished(n, c):
        files = [detection_file(out, n, x) for x in CAMERAS] if c is None else [
            track_file(out, slug, c, n), track_file(out, slug, c, n, "tracks_scored")]
        key = n if c is None else f"{n}_{c}"
        return all(f.exists() for f in files) and log.get(key, {}).get("status") == "ok"

    todo = [(n, c) for n in names for c in cams if not finished(n, c)]
    total = sum(length.values()) * len(cams)
    before = total - sum(length[n] for n, _ in todo)
    if not todo:
        print(f"{stage}: all {len(names)} sequences are already finished")
        return True
    ctx = mp.get_context("spawn")
    jobs, events = ctx.Queue(), ctx.Queue()
    for j in sorted(todo, key=lambda j: names.index(j[0])):
        jobs.put(j)
    workers = min(workers, len(todo))
    procs = [ctx.Process(target=_worker, args=(kind, slug, entry, out, jobs, events)) for _ in range(workers)]
    for _ in procs:
        jobs.put(None)
    for p in procs:
        p.start()
    start, part, whole, failures, alive, last, shown = time.time(), {}, 0, [], workers, 0, 0
    left_jobs = {n if c is None else f"{n}_{c}" for n, c in todo}

    def report():
        nonlocal shown
        now = whole + sum(part.values())
        speed = now / max(time.time() - start, 1e-6)
        done_seq = sum(not any(k.split("_")[0] == n for k in left_jobs) for n in names)
        write_json(out / "progress.json", {
            "stage": stage, "done": before + now, "total": total, "percent": round(100 * (before + now) / total, 1),
            "seconds_left": round((total - before - now) / speed) if speed else None, "frames_per_second": round(speed, 1),
            "sequences_done": done_seq, "sequences": len(names), "failures": failures,
            "time": time.strftime("%Y-%m-%d %H:%M:%S")})
        tenth = 10 * (before + now) // total
        if tenth > shown and speed:
            shown = tenth
            print(f"{stage}: {10 * tenth}%, about {(total - before - now) / speed / 60:.0f} min left", flush=True)

    import queue
    while alive:
        try:
            what, key, info = events.get(timeout=5)
        except queue.Empty:
            what = None
            if not any(p.is_alive() for p in procs) and events.empty():
                break
        if what == "frames":
            part[key] = info
        elif what in ("done", "failed"):
            part.pop(key, None)
            if what == "done":
                want = length[key.split("_")[0]]
                if info["frames"] != want:
                    what, info = "failed", f"{info['frames']} frames processed, the toolkit says {want}"
            if what == "done":
                whole += info["frames"]
                left_jobs.discard(key)
                log[key] = {"status": "ok", **info, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
            else:
                failures.append(key)
                log[key] = {"status": "failed", "error": info}
                print(f"FAILED {stage} {key}\n{info}", flush=True)
            write_json(log_file, log)
        elif what == "exit":
            alive -= 1
        if what in ("done", "failed") or time.time() - last > 5:
            last = time.time()
            report()
    for p in procs:
        p.join()
    report()
    sec = time.time() - start
    print(f"{stage}: {whole} frames in {sec:.0f} s ({whole / sec:.1f} per second), {len(left_jobs)} unfinished", flush=True)
    return not left_jobs
