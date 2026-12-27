"""Check the switchable tracker against the authors' original classes.

Three settings can also be reached with the originals: everything on, no Event cue (without
--use_event_3) and the short buffer (--track_buffer 30). In these the rows must be identical.
Every other combination must run to the end and give a valid file.

  python -m mmuav_eval.check_switches --out DIR --seq 0793 [--frames 600]
"""
import argparse
import copy
import itertools
import sys
from pathlib import Path

from .adapters.base import track_rows
from .common import CAMERAS
from .detect import detection_file, load_detections
from .sequences import images, load_sequence


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seq", required=True)
    ap.add_argument("--frames", type=int, default=600)
    a = ap.parse_args()
    from . import authors
    authors.prepare()
    _, args = authors.settings()
    from tracker.ma_sort2_event import MASORT2
    from tracker.ma_sort_event import MASORT
    from .mmasort.systems import SWITCHES, Refused, resolve
    from .mmasort.tracker import make_tracker

    seq, bad = load_sequence(a.seq), 0
    combos = {r for n in range(len(SWITCHES) + 1) for c in itertools.combinations(SWITCHES, n) for r in [_try(resolve, c, Refused)] if r}
    singles = sorted({r for s in SWITCHES for r in [_try(resolve, [x for x in SWITCHES if x != s], Refused)] if r})
    least = [("A1",), ("AREID", "A2"), ("MREID", "A1", "A3")]
    print(f"{len(combos)} allowed combinations")
    for cam in CAMERAS:
        dets = load_detections(detection_file(a.out, a.seq, cam))[:a.frames]
        frames = list(images(seq.frames[cam][:a.frames], seq.frames["event"][:a.frames]))

        def run(tracker):
            return [track_rows(tracker.update(d.copy(), i, e)) if len(d) else [] for d, (i, e) in zip(dets, frames)]

        def original(**change):
            b = copy.copy(args)
            vars(b).update(change)
            return run((MASORT if cam == "rgb" else MASORT2)(b, frame_rate=30))

        full = original()
        for name, on, want in (("everything on", SWITCHES, full),
                               ("MREID off", tuple(s for s in SWITCHES if s != "MREID"), original(use_event_3=False)),
                               ("TB off", tuple(s for s in SWITCHES if s != "TB"), original(track_buffer=30))):
            got = run(make_tracker(cam, args, on))
            same = got == want
            bad += not same
            print(f"{cam} {name}: {sum(map(len, got))} rows, identical to the original: {same}", flush=True)
        for on in singles + least:
            got = run(make_tracker(cam, args, on))
            ids = {r[0] for f in got for r in f}
            print(f"{cam} on={','.join(on)}: {sum(map(len, got))} rows, {len(ids)} tracks", flush=True)
            bad += (not ids and any(full)) or any(len({r[0] for r in f}) != len(f) for f in got)
    print("ALL OK" if not bad else f"{bad} PROBLEMS")
    return bool(bad)


def _try(resolve, c, refused):
    try:
        return resolve(c)[0]
    except refused:
        return None


if __name__ == "__main__":
    sys.exit(main())
