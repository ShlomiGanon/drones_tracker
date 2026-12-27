"""Check a finished side-by-side video by reading the MP4 itself.

  python -m mmuav_eval.check_clip --out DIR --name B_rgb_0335

1. Format: 450 frames, 1920x1080, 30 per second, H.264.
2. All three panels show the same source frame, and it is the expected one.
3. Pauses are exactly 1 second, lie on the event frames of events.csv, and only the
   panels with an event have a red border.
4. The zoom box has one place and size on every frame, pauses included, in all three panels,
   and no other corner ever holds one.
5. Every colour change and gap in the bars has its event in events.csv, and the reverse.
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .clip import H, TOTAL, W, ffmpeg
from .common import LABEL_STEP
from .run import competitors
from .sequences import load_sequence, read_image

SLUGS = ["mmasort"] + [e["slug"] for e in competitors().values() if e["role"] == "main"]
X0, X1, BAR_TOP, BAR_STEP = 230, W - 40, 712 + 8, 88
SEARCH = 3                      # compare with source frames up to 3 before and after


def is_red(px):
    r, g, b = (int(v) for v in px)
    return r > 200 and g < 120 and b < 120


def outline_error(view, x, y, w, h):
    """How far the four edges at this place are from the zoom box's light outline."""
    e = np.concatenate([view[y - 1, x - 1:x + w + 1], view[y + h, x - 1:x + w + 1], view[y - 1:y + h + 1, x - 1], view[y - 1:y + h + 1, x + w]])
    return float(np.abs(e.astype(np.int16) - 240).mean())


def find_zoom(view, box):
    """Search the panel for the zoom box, without assuming that it is in the expected place."""
    x, y, w, h = box
    hh, ww = view.shape
    m = 12
    places = {(cx + dx, cy + dy, w + dw, h + dh) for cx in (m, ww - w - m) for cy in (m, hh - h - m)
              for dx in range(-3, 4) for dy in range(-3, 4) for dw, dh in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))}
    fits = {p: outline_error(view, *p) for p in places}
    return min(fits, key=fits.get), min(fits.values()), [p for p, e in fits.items() if e < 20 and (abs(p[0] - x) > 6 or abs(p[1] - y) > 6)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--name", required=True)
    a = ap.parse_args()
    folder = a.out / "side_by_side" / a.name
    video = folder / f"{a.name}.mp4"
    info = json.loads((folder / "clip.json").read_text())
    events = list(csv.DictReader(open(folder / "events.csv")))
    start, end = info["start"], info["end"]
    problems = []

    probe = json.loads(subprocess.run([str(Path(ffmpeg()).with_name("ffprobe.exe")), "-v", "error", "-count_frames", "-show_entries",
                       "stream=codec_name,width,height,r_frame_rate,nb_read_frames,duration", "-of", "json", str(video)],
                       capture_output=True, text=True, check=True).stdout)["streams"][0]
    want = {"codec_name": "h264", "width": W, "height": H, "r_frame_rate": "30/1", "nb_read_frames": str(TOTAL)}
    problems += [f"{k} is {probe[k]}, expected {v}" for k, v in want.items() if probe[k] != v]
    if abs(float(probe["duration"]) - 15) > 0.01:
        problems.append(f"duration {probe['duration']}")

    stops = sorted({int(e["frame"]) for e in events})
    order = [x for f in range(start, end + 1) for x in ([(f, True)] * 30 if f in stops else []) + [(f, False)]]
    if len(order) != TOTAL:
        problems.append(f"events.csv gives {len(order)} frames, not {TOTAL}")

    paths = load_sequence(info["sequence"]).frames[info["camera"]]
    cache = {}

    def source(f):
        if f not in cache:
            for k in [k for k in cache if k < f - 3 * SEARCH]:
                del cache[k]
            # the same resizing as in the renderer: up to double size and back
            img = read_image(paths[f - 1])
            big = Image.fromarray(cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)[..., ::-1])
            cache[f] = np.asarray(big.resize((img.shape[1], img.shape[0]), Image.LANCZOS))[..., 1].astype(np.float32)
        return cache[f]

    ph = source(start).shape[0]
    top = 80 + (512 - ph) // 2
    p = subprocess.Popen([ffmpeg(), "-loglevel", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    zooms = set()
    shown, borders, last, weakest, apart = [], [], None, 1e9, 0.0
    for k, (f, paused) in enumerate(order):
        im = np.frombuffer(p.stdout.read(W * H * 3), np.uint8)
        if im.size != W * H * 3:
            problems.append(f"video ends at frame {k}")
            break
        im = im.reshape(H, W, 3)
        near = [g for g in range(f - SEARCH, f + SEARCH + 1) if 1 <= g <= len(paths)]
        best, margin = [], []
        for t in range(3):
            panel = im[top + 12:top + ph - 12, t * 640 + 12:t * 640 + 628, 1].astype(np.float32)
            h8, w8 = panel.shape[0] // 8, panel.shape[1] // 8
            err = np.stack([((panel - source(g)[12:ph - 12, 12:628]) ** 2)[:h8 * 8, :w8 * 8].reshape(h8, 8, w8, 8).mean(axis=(1, 3))
                            for g in near])
            clean = err.min(axis=0) < 150        # leaves out the blocks with boxes and circle
            zx, zy, zw, zh = info["zoom_box"]    # and the fixed zoom box
            clean[max(zy - 14, 0) // 8:(zy + zh - 10) // 8 + 1, max(zx - 14, 0) // 8:(zx + zw - 10) // 8 + 1] = False
            err = err[:, clean].mean(axis=1)
            best.append(near[int(np.argmin(err))])
            margin.append(np.partition(err, 1)[1] / max(err.min(), 1e-6))
        shown.append(best)
        weakest = min(weakest, *margin)
        view = [im[top + 12:top + ph - 12, t * 640 + 12:t * 640 + 628, 1].astype(np.int16) for t in range(3)]
        apart = max(apart, *(float(np.median(np.abs(view[0] - v))) for v in view[1:]))
        if len(set(best)) != 1:
            problems.append(f"video frame {k}: the panels show source frames {best}")
        elif best[0] != f:
            problems.append(f"video frame {k}: source frame {best[0]} is shown, expected {f}")
        for t in range(3):
            place, err, other = find_zoom(im[top:top + ph, t * 640:t * 640 + 640, 1], info["zoom_box"])
            zooms.add(place)
            if list(place) != info["zoom_box"] or err > 20 or other:
                problems.append(f"video frame {k}, panel {t + 1}: zoom box at {place} (error {err:.0f}), others {other[:2]}")
        red = [is_red(im[84, t * 640 + 320]) and is_red(im[300, t * 640 + 5]) for t in range(3)]
        borders.append(red)
        hit = [paused and any(int(e["frame"]) == f and e["tracker"] == s for e in events) for s in SLUGS]
        if red != hit:
            problems.append(f"video frame {k} (source {f}): red borders {red}, events.csv says {hit}")
        last = im
    if p.stdout.read(1):
        problems.append("the video has more frames than expected")
    p.wait()

    # pauses, from the red borders seen in the video
    seen, k = [], 0
    while k < len(borders):
        if any(borders[k]):
            n = next((j for j in range(k, len(borders)) if not any(borders[j])), len(borders)) - k
            seen.append((shown[k][0], n))
            k += n
        else:
            k += 1
    if seen != [(f, 30) for f in stops]:
        problems.append(f"pauses in the video {seen}, event frames {stops}")

    # the finished bars, read from the last video frame
    marks = list(range(start, end + 1, LABEL_STEP))
    at = lambda f: X0 + (X1 - X0) * (f - start) / (end - start + 1)
    changes = 0
    for t, slug in enumerate(SLUGS):
        y = BAR_TOP + t * BAR_STEP
        ev = {(int(e["frame"]), e["event"]) for e in events if e["tracker"] == slug}
        found, colours, prev, last_id = set(), [], "first", None
        for f in marks:
            px = last[y + 8, int((at(f) + at(min(f + LABEL_STEP, end + 1))) / 2)].astype(int)
            colour = None if px.max() < 75 else tuple(px)
            same = lambda u, v: u is not None and v is not None and max(abs(x - z) for x, z in zip(u, v)) < 25
            if colour is None and prev != "first" and prev is not None:
                found.add((f, "MISS"))
            if colour is not None and last_id is not None and not same(colour, last_id):
                found.add((f, "ID SWITCH"))
            last_id = colour if colour is not None else last_id
            prev = colour
            colours.append(colour)
            tick = is_red(last[y - 3, int(round(at(f)))])
            if tick != any(e[0] == f for e in ev):
                problems.append(f"{slug}: red tick at {f} is {tick}")
        changes += len(found)
        if found != ev:
            problems.append(f"{slug}: bar shows {sorted(found)}, events.csv has {sorted(ev)}")

    print(f"{a.name}: {probe['nb_read_frames']} frames, {probe['duration']} s, {probe['codec_name']} {probe['width']}x{probe['height']}; "
          f"panels compared on {len(shown)} frames (next best source frame fits at least {weakest:.2f} times worse, "
          f"median difference between panels at most {apart:.0f} of 255); pauses at {[f for f, _ in seen]}; {changes} bar changes, {len(events)} events; "
          f"zoom box {info['zoom_corner']}, places found in {len(shown) * 3} panels: {sorted(zooms)}; "
          + ("ALL OK" if not problems else f"{len(problems)} PROBLEMS"))
    for m in problems[:12]:
        print("  ", m)
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
