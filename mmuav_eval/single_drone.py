"""Find 15-second windows with exactly one labelled drone, and count who wins in them.

  python -m mmuav_eval.single_drone --out DIR [--fixed-list 121]

Reads the saved tracks and detections only. A window starts on a labelled frame and has
450 - 30 x pauses frames, as in clip.py (a pause = a frame with a confirmed event, at most 4).
Every labelled frame of the window must have exactly one label, always the same drone, and no
other drone may be labelled on any frame in between. Writes side_by_side/one_drone_windows.csv
and one_drone_counts.json.
"""
import argparse
import csv
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

from .common import CAMERAS, LABEL_STEP, fixed_list, write_json
from .detect import detection_file, load_detections
from .events import boxes_by_frame, label_file, main_trackers, match_sequence
from .run import expected_length, track_file

LONG, PAUSE, MOST = 450, 30, 4


def raw_labels(camera, name):
    """frame -> set of label ids, on every frame"""
    out = {}
    for line in open(label_file(camera, name)):
        p = line.split(",")
        if float(p[6]) != 0:
            out.setdefault(int(p[0]), set()).add(int(p[1]))
    return out


def one_drone(gt, raw, start, end):
    marks = range(start, end + 1, LABEL_STEP)
    ids = {b[0] for f in marks for b in gt.get(f, [])}
    if len(ids) != 1 or any(len(gt.get(f, [])) != 1 for f in marks):
        return None
    if set().union(*(raw.get(f, set()) for f in range(start, end + 1))) != ids:
        return None
    return ids.pop()


def verdict(n):
    comp = [n[t] for t in n if t != "mmasort"]
    m = n["mmasort"]
    if min(comp) < m:
        return "a competitor has fewer events"
    if m < min(comp):
        return "MMA-SORT has fewer events than both"
    return "no events at all" if not m and not max(comp) else "MMA-SORT equal to the better competitor"


def search(out, job):
    camera, name = job
    gt, raw = boxes_by_frame(label_file(camera, name), labels=True), raw_labels(camera, name)
    other = boxes_by_frame(label_file("ir" if camera == "rgb" else "rgb", name), labels=True)
    length, tr = expected_length(name), main_trackers()
    res = {t: match_sequence(gt, boxes_by_frame(track_file(out, t, camera, name, "tracks_scored"))) for t in tr}
    rows, count, det = [], Counter(), None
    for start in range(1, length - (LONG - PAUSE * MOST) + 2, LABEL_STEP):
        shortest = start + LONG - PAUSE * MOST - 1
        if one_drone(gt, raw, start, shortest) is None:
            continue
        count["one-drone, 330 frames"] += 1
        for pauses in range(MOST + 1):
            end = start + LONG - PAUSE * pauses - 1
            ev = {t: [e for e in res[t][1] if start < e["frame"] <= end] for t in tr}
            if len({e["frame"] for t in tr for e in ev[t]}) == pauses:
                break
        else:
            n = {t: sum(start < e["frame"] <= shortest for e in res[t][1]) for t in tr}
            count["not a 15 s clip: more than 4 pauses or no fitting length"] += 1
            count["not a 15 s clip | " + verdict(n)] += 1
            continue
        gid = one_drone(gt, raw, start, end) if end <= length else None
        if gid is None:
            count["not a 15 s clip: a longer window leaves the sequence or has not exactly one drone"] += 1
            continue
        ev = {t: [e for e in ev[t] if e["gt"] == gid] for t in tr}
        n = {t: len(ev[t]) for t in tr}
        marks = range(start, end + 1, LABEL_STEP)
        held = {res["mmasort"][0][gid][f] for f in marks}
        clear = not n["mmasort"] and None not in held and len(held) == 1 and all(n[t] for t in tr if t != "mmasort")
        reverse = [t for t in tr if t != "mmasort" and not n[t] and n["mmasort"] and None not in {res[t][0][gid][f] for f in marks}]
        count["15 s clip possible"] += 1
        count["15 s | " + verdict(n)] += 1
        count["15 s | clear win of MMA-SORT (rule 2)"] += clear
        count["15 s | clear win of a competitor (it keeps one ID, MMA-SORT has an event)"] += bool(reverse)
        row = {"camera": camera, "sequence": name, "start": start, "end": end, "label_id": gid, "pauses": pauses, "clear_win": int(clear)}
        for t in tr:
            row |= {f"{t}_switches": sum(e["event"] == "ID SWITCH" for e in ev[t]), f"{t}_misses": sum(e["event"] == "MISS" for e in ev[t])}
        box = np.array([gt[f][0][1:] for f in marks])
        row["size"] = round(float(np.sqrt(np.median(box[:, 2] * box[:, 3]))), 1)
        row["other_camera_drones"] = max(len(other.get(f, [])) for f in marks)
        if clear:                               # strong boxes that are not on the drone: a hint of a second one
            det = det or load_detections(detection_file(out, name, camera))
            at = np.array([[np.interp(f, list(marks), box[:, k] + box[:, k + 2] / 2) for k in (0, 1)] for f in range(start, end + 1)])
            far = 0
            for f in range(start, end + 1):
                d = det[f - 1]
                if len(d):
                    c = (d[:, :2] + d[:, 2:4]) / 2
                    far += bool(((np.abs(c - at[f - start]).max(1) > 60) & (d[:, 4] * d[:, 5] > 0.3)).any())
            row["frames_with_other_boxes"] = far
        rows.append(row)
    return rows, count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fixed-list", type=int, default=121)
    a = ap.parse_args()
    jobs = [(c, s) for c in CAMERAS for s in fixed_list(a.fixed_list)]
    with ProcessPoolExecutor(8) as pool:
        found = list(pool.map(partial(search, a.out.resolve()), jobs))
    rows = [r for f, _ in found for r in f]
    counts = {c: dict(sorted(sum((n for (cam, _), (_, n) in zip(jobs, found) if cam == c), Counter()).items())) for c in CAMERAS}
    counts["sequences with a 15 s one-drone window"] = {c: len({r["sequence"] for r in rows if r["camera"] == c}) for c in CAMERAS}
    counts["sequences with a clear win of MMA-SORT"] = {c: sorted({r["sequence"] for r in rows if r["camera"] == c and r["clear_win"]}) for c in CAMERAS}
    folder = a.out / "side_by_side"
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(folder / "one_drone_windows.csv", "w", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)
    write_json(folder / "one_drone_counts.json", counts)
    print(json.dumps(counts, indent=1))
    best = {}
    for r in sorted((r for r in rows if r["clear_win"]), key=lambda r: (r["frames_with_other_boxes"], -r["size"])):
        best.setdefault((r["camera"], r["sequence"]), []).append(r)
    for (c, s), v in sorted(best.items(), key=lambda k: -k[1][0]["size"]):
        r = v[0]
        sm = lambda t: f"{r[t + '_switches']}s{r[t + '_misses']}m"
        print(c, s, f"windows {len(v)}, best {r['start']}-{r['end']}, size {r['size']}, pauses {r['pauses']}, BoT {sm('botsort')}, OC {sm('ocsort')}, other boxes {r['frames_with_other_boxes']}, other camera {r['other_camera_drones']}")


if __name__ == "__main__":
    main()
