"""Confirmed misses and ID switches on labelled frames, and the search for a clear clip.

  python -m mmuav_eval.events --out DIR

Labels exist only on frames 1, 21, 41, ... so nothing between them is ever counted.
The matching repeats the toolkit's CLEAR metric, and the ID switches of each sequence
must equal the toolkit's number.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

from .common import CAMERAS, LABEL_STEP, fixed_list, toolkit_dir
from .run import expected_length, track_file
from .tables import trackers, write_csv

EPS = np.finfo("float").eps


def boxes_by_frame(path, labels=False):
    """frame -> list of (id, x, y, w, h)"""
    out = {}
    for line in open(path):
        p = line.strip().split(",")
        if len(p) < 7 or int(p[0]) % LABEL_STEP != 1:
            continue
        if labels and (float(p[6]) == 0 or int(float(p[7])) != 0):    # as in the toolkit
            continue
        out.setdefault(int(p[0]), []).append((int(p[1]), *map(float, p[2:6])))
    return out


def label_file(camera, name):
    return toolkit_dir() / "data" / "gt" / "MMMUAV" / f"MMMUAV{camera}-test" / name / "gt" / "gt.txt"


def iou(a, b):
    a, b = np.array(a, float).reshape(-1, 4), np.array(b, float).reshape(-1, 4)
    a1, b1 = a[:, :2] + a[:, 2:], b[:, :2] + b[:, 2:]
    wh = np.minimum(a1[:, None], b1[None]) - np.maximum(a[:, None, :2], b[None, :, :2])
    inter = np.prod(np.maximum(wh, 0), axis=2)
    return inter / (np.prod(a[:, 2:], 1)[:, None] + np.prod(b[:, 2:], 1)[None] - inter)


def match_sequence(gt, tr):
    """Return (state, events). state[gt id][frame] = matched track ID or None."""
    state, events, last, prev, open_miss, seen = {}, [], {}, {}, set(), {}
    for f in sorted(gt):
        g, t = gt[f], tr.get(f, [])
        now = {}
        if t:
            sim = iou([x[1:] for x in g], [x[1:] for x in t])
            score = 1000.0 * np.array([[prev.get(a[0]) == b[0] for b in t] for a in g]) + sim
            score[sim < 0.5 - EPS] = 0
            for r, c in zip(*linear_sum_assignment(-score)):
                if score[r, c] > EPS:
                    now[g[r][0]] = t[c][0]
        for gid, *box in g:
            hist = seen.setdefault(gid, [])
            tid = now.get(gid)
            state.setdefault(gid, {})[f] = tid
            if tid is None:
                if hist and hist[-1][1] is not None:
                    events.append({"frame": f, "event": "MISS", "gt": gid, "old": hist[-1][1], "new": None, "box": box})
                elif len(hist) == 1:              # unmatched on both of its first labelled frames
                    events.append({"frame": hist[0][0], "event": "MISS", "gt": gid, "old": None, "new": None, "box": hist[0][2]})
            else:
                if gid in last and last[gid] != tid:
                    events.append({"frame": f, "event": "ID SWITCH", "gt": gid, "old": last[gid], "new": tid, "box": box})
                last[gid] = tid
            hist.append((f, tid, box))
        if t:                                     # the toolkit keeps the pairing over frames without tracks
            prev = now
    return state, sorted(events, key=lambda e: e["frame"])


def main_trackers():
    return [t for t, (_, role) in trackers().items() if role == "main"]


def candidates(gt, res, length, camera, name):
    """Windows for a 15 s clip: 450 frames, of which every pause on an event takes 30."""
    return [c for pauses in (1, 2, 3, 4) for c in windows(gt, res, length, camera, name, 450 - 30 * pauses, pauses)]


def windows(gt, res, length, camera, name, window, wanted_pauses):
    """Windows starting on a labelled frame, following one drone, with this number of pauses."""
    out, comp = [], [t for t in res if t != "mmasort"]
    for start in range(1, length - window + 2, LABEL_STEP):
        marks = list(range(start, start + window, LABEL_STEP))
        for gid in {b[0] for b in gt.get(start, [])}:
            boxes = [next((b for b in gt.get(f, []) if b[0] == gid), None) for f in marks]
            if any(b is None for b in boxes):
                continue
            ev = {t: [e for e in res[t][1] if e["gt"] == gid and start < e["frame"] < start + window] for t in res}
            n = {t: len(ev[t]) for t in res}
            if res["mmasort"][0][gid][start] is None:
                continue
            pauses = {e["frame"] for t in res for e in ev[t]}
            if len(pauses) != wanted_pauses or not all(n["mmasort"] <= n[t] for t in comp) or sum(n[t] > n["mmasort"] for t in comp) == 0:
                continue
            held = sum(res["mmasort"][0][gid][f] is not None for f in marks)
            out.append({"camera": camera, "sequence": name, "start": start, "end": start + window - 1, "gt": gid,
                        "beats": sum(n[t] > n["mmasort"] for t in comp), "mma_events": n["mmasort"], "mma_matched": f"{held}/{len(marks)}",
                        "switches": {t: sum(e["event"] == "ID SWITCH" for e in ev[t]) for t in res},
                        "misses": {t: sum(e["event"] == "MISS" for e in ev[t]) for t in res},
                        "event_frames": sorted(pauses), "size": round(float(np.sqrt(np.median([b[3] * b[4] for b in boxes]))), 1),
                        "drones": max(len(gt.get(f, [])) for f in marks)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fixed-list", type=int, default=40)
    a = ap.parse_args()
    scores = json.loads((a.out / "comparison" / "all_scores.json").read_text())
    rows, cands, bad = [], [], 0
    for c in CAMERAS:
        for s in fixed_list(a.fixed_list):
            gt = boxes_by_frame(label_file(c, s), labels=True)
            res = {t: match_sequence(gt, boxes_by_frame(track_file(a.out, t, c, s, "tracks_scored"))) for t in main_trackers()}
            for t, (_, ev) in res.items():
                n, want = sum(e["event"] == "ID SWITCH" for e in ev), scores[f"{t}_{c}"]["per_sequence"][s]["IDSW"]
                if n != want:
                    bad += 1
                    print(f"DIFFERENT {t} {c} {s}: {n} switches here, {want} in the toolkit")
                rows += [[c, s, e["frame"], t, e["event"], e["gt"], e["old"], e["new"], *e["box"]] for e in ev]
            cands += candidates(gt, res, expected_length(s), c, s)
    folder = a.out / "side_by_side"
    write_csv(folder / "all_events.csv", ["camera", "sequence", "frame", "tracker", "event", "label_id", "old_id", "new_id", "x", "y", "w", "h"], rows)
    cands.sort(key=lambda k: (-k["beats"], k["mma_events"], -sum(k["switches"].values()), -k["size"]))
    (folder / "candidates.json").write_text(json.dumps(cands, indent=1))
    print(f"{len(rows)} events, ID switches equal the toolkit: {'yes' if not bad else f'NO, {bad} differ'}; {len(cands)} candidate windows")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
