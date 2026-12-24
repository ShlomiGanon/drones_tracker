"""Side-by-side video: MMA-SORT, BoT-SORT and OC-SORT on the same frames, with one ID bar each.

  python -m mmuav_eval.clip --out DIR --camera ir --seq 0001 --start 341 --gt 1 --name clip1 [--stills]

The clip lasts 15 seconds including a 1-second pause on every labelled frame with a
confirmed event. Events come from events.py and lie only on labelled frames.
"""
import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.optimize import lsq_linear
from scipy.sparse import diags, identity, vstack

from .common import LABEL_STEP, WORK
from .events import boxes_by_frame, label_file, main_trackers, match_sequence
from .run import track_file
from .sequences import load_sequence, read_image
from .tables import trackers

W, H, FPS, TOTAL, PAUSE = 1920, 1080, 30, 450, 30
TITLE, PANEL, CAPTION, BARS = 80, 512, 120, 270
ZOOM, MARGIN, PULL = 3, 12, 1.0           # the margin keeps the zoom box clear of the red border
BG, INK, DIM, RED = (18, 20, 24), (240, 240, 240), (150, 155, 165), (255, 70, 60)
COLOURS = [(86, 180, 233), (240, 228, 66), (0, 190, 140), (204, 121, 167), (230, 159, 0),
           (150, 130, 255), (170, 220, 120), (255, 180, 190), (120, 220, 230), (200, 200, 200)]


def font(size, bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/" + ("arialbd.ttf" if bold else "arial.ttf"), size)


def full_boxes(path):
    out = {}
    for line in open(path):
        p = line.split(",")
        out.setdefault(int(p[0]), []).append((int(p[1]), *map(float, p[2:6])))
    return out


class Clip:
    def __init__(self, out, camera, seq, start, gid):
        self.camera, self.seq, self.start, self.gid = camera, seq, start, gid
        self.tr = main_trackers()
        self.names = {t: n for t, (n, _) in trackers().items()}
        self.gt = boxes_by_frame(label_file(camera, seq), labels=True)
        self.tracks = {t: full_boxes(track_file(out, t, camera, seq)) for t in self.tr}
        self.res = {t: match_sequence(self.gt, boxes_by_frame(track_file(out, t, camera, seq, "tracks_scored"))) for t in self.tr}
        self.images = load_sequence(seq).frames[camera]
        for pauses in range(0, 5):
            self.end = start + TOTAL - PAUSE * pauses - 1
            ev = [dict(e, tracker=t) for t in self.tr for e in self.res[t][1] if e["gt"] == gid and start < e["frame"] <= self.end]
            if len({e["frame"] for e in ev}) == pauses:
                break
        else:
            raise SystemExit("STOP: this window has more than 4 pauses or no fitting length")
        self.events = sorted(ev, key=lambda e: e["frame"])
        self.marks = list(range(start, self.end + 1, LABEL_STEP))
        self.colour = {t: {} for t in self.tr}
        for t in self.tr:
            for f in self.marks:
                i = self.res[t][0][gid].get(f)
                if i is not None:
                    self.colour[t].setdefault(i, COLOURS[len(self.colour[t]) % len(COLOURS)])
        self.choice = self.choose_inset()
        self.inset = self.choice["box"]
        self.view = self.zoom_path()

    def drone_boxes(self, frame):
        """All trackers' boxes of the followed drone, and its label on a labelled frame."""
        mark = frame - (frame - 1) % LABEL_STEP
        out = [b[1:] for b in self.gt.get(frame, []) if b[0] == self.gid and (frame - 1) % LABEL_STEP == 0]
        for t in self.tr:
            ids = {self.res[t][0][self.gid].get(m) for m in (mark, mark + LABEL_STEP)} - {None}
            out += [b[1:] for b in self.tracks[t].get(frame, []) if b[0] in ids]
        return out

    def positions(self):
        """Centre and size of the drone on every frame; frames without any box are interpolated."""
        fs, rows = [], []
        for f in range(self.start, self.end + 1):
            boxes = self.drone_boxes(f)
            if boxes:
                fs.append(f)
                x, y, w, h = np.median(np.array(boxes), axis=0)
                rows.append((x + w / 2, y + h / 2, w, h))
        r = np.arange(self.start, self.end + 1)
        return np.stack([np.interp(r, fs, col) for col in np.array(rows).T], axis=1)

    def zoom_path(self):
        """A smooth path for the picture inside the zoom box, the same for all panels.

        It changes speed as little as possible while the whole drone and its ID number stay inside
        the view, near the middle.
        It only moves the view and is never used to judge anything."""
        pos, path = self.positions(), []
        n = len(pos)
        second = diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(n - 2, n))
        for k, view in enumerate((self.inset[2] / ZOOM, self.inset[3] / ZOOM)):
            room = view / 2 - pos[:, 2 + k] / 2
            before, after = np.clip(room - 3, 1.0, None), np.clip(room - (15 if k else 3), 1.0, None)   # 15: the ID number above the box
            middle = pos[:, k] + (after - before) / 2
            # The view also stays inside the image, so it slows down before the edge instead of hitting it.
            edge = (view / 2, read_image(self.images[0]).shape[1 - k] - view / 2)
            low, high = np.clip(pos[:, k] - before, *edge), np.clip(pos[:, k] + after, *edge)
            high = np.maximum(high, low + 1e-3)
            pull = PULL
            res = lsq_linear(vstack([second * 10, identity(n) * pull]).tocsr(), np.concatenate([np.zeros(n - 2), middle * pull]),
                             bounds=(low, high), tol=1e-10, max_iter=500)
            path.append(res.x)
        return dict(zip(range(self.start, self.end + 1), zip(*(p.tolist() for p in path))))

    def choose_inset(self):
        """One fixed place for the zoom box: the corner that the drone, all trackers' boxes, their ID
        numbers and the red circles enter least over the whole clip. If no corner is free, a smaller
        box is tried. Equal corners: the first in the list."""
        hh, ww = read_image(self.images[self.start - 1]).shape[:2]
        circles = [dict(self.labels_at(e["frame"]))[self.gid] for e in self.events]
        report = []
        for w, h in ((192, 144), (160, 120), (128, 96)):
            for corner, (x, y) in {"top right": (ww - w - MARGIN, MARGIN), "bottom right": (ww - w - MARGIN, hh - h - MARGIN),
                                   "top left": (MARGIN, MARGIN), "bottom left": (MARGIN, hh - h - MARGIN)}.items():
                inside = lambda bx, by, bw, bh, up=0: bx - 3 < x + w and bx + bw + 3 > x and by - 3 - up < y + h and by + bh + 3 > y
                covered = [f for f in range(self.start, self.end + 1) if any(inside(*b, up=16) for b in self.drone_boxes(f))]
                others = sum(any(inside(*b[1:], up=16) for t in self.tr for b in self.tracks[t].get(f, [])) for f in range(self.start, self.end + 1))
                rings = sum(inside(cx - 26, cy - 26, 52, 52) for cx, cy in circles)
                report.append({"corner": corner, "box": [x, y, w, h], "covered_frames": covered, "any_box_frames": others, "red_circles": rings})
            best = min(report[-4:], key=lambda r: (len(r["covered_frames"]) + r["red_circles"], r["any_box_frames"]))
            if not best["covered_frames"] and not best["red_circles"]:
                break
        self.inset_report = report
        return best

    def labels_at(self, frame):
        return [(b[0], (b[1] + b[3] / 2, b[2] + b[4] / 2)) for b in self.gt[frame]]

    def panel(self, t, frame, base, event):
        scale = 2                                   # draw at double size for thin, clean lines
        img = cv2.resize(base, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        im = Image.fromarray(img[..., ::-1])
        d = ImageDraw.Draw(im)
        if (frame - 1) % LABEL_STEP == 0:
            for _, x, y, w, h in self.gt.get(frame, []):
                d.rectangle([scale * (x - 3), scale * (y - 3), scale * (x + w + 3), scale * (y + h + 3)], outline=(255, 255, 255), width=1)
        for i, x, y, w, h in self.tracks[t].get(frame, []):
            col = self.colour[t].get(i, (160, 160, 160))
            d.rectangle([scale * x, scale * y, scale * (x + w), scale * (y + h)], outline=col, width=3)
            d.text((scale * x, scale * y - 32), str(i), fill=col, font=font(26, True), stroke_width=2, stroke_fill=(0, 0, 0))
        hh, ww = base.shape[:2]
        if event:
            cx, cy = dict(self.labels_at(frame))[self.gid]
            d.ellipse([scale * (cx - 26), scale * (cy - 26), scale * (cx + 26), scale * (cy + 26)], outline=RED, width=5)
        # zoom inset: a fixed box, the same place, size and region in all three panels
        px, py, w3, h3 = self.inset
        cx, cy = self.view[frame]
        zw, zh = w3 / ZOOM, h3 / ZOOM
        x0, y0 = min(max(cx - zw / 2, 0), ww - zw), min(max(cy - zh / 2, 0), hh - zh)
        z = im.resize((w3, h3), Image.BICUBIC, box=(scale * x0, scale * y0, scale * (x0 + zw), scale * (y0 + zh)))
        im = im.resize((ww, hh), Image.LANCZOS)
        im.paste(z, (px, py))
        d = ImageDraw.Draw(im)
        d.rectangle([px - 1, py - 1, px + w3, py + h3], outline=INK, width=1)
        d.text((px + 4, py + h3 - 18), "zoom 3x", fill=INK, font=font(14), stroke_width=1, stroke_fill=(0, 0, 0))
        return im

    def bars(self, d, frame, top):
        x0, x1 = 230, W - 40
        span = self.end - self.start + 1
        at = lambda f: x0 + (x1 - x0) * (f - self.start) / span
        for k, t in enumerate(self.tr):
            y = top + 8 + k * 88
            d.text((40, y + 20), self.names[t], fill=INK, font=font(28, True))
            d.rectangle([x0, y, x1, y + 64], fill=(38, 41, 48))
            shown = None
            for f in self.marks:
                if f > frame:
                    break
                i = self.res[t][0][self.gid].get(f)
                a, b = at(f), at(min(f + LABEL_STEP, frame + 1, self.end + 1))
                if i is not None:
                    d.rectangle([a, y, b, y + 64], fill=self.colour[t][i])
                    if i != shown and b - a > 12:
                        d.text((a + 6, y + 18), f"ID {i}" if at(f + LABEL_STEP) - at(f) > 60 else str(i), fill=(0, 0, 0), font=font(24, True))
                    if i != shown and b - a > 12:
                        shown = i
                else:
                    shown = None
            for f in self.marks:
                d.line([at(f), y + 58, at(f), y + 64], fill=(90, 95, 105), width=1)
            for e in self.events:
                if e["tracker"] == t and e["frame"] <= frame:
                    d.rectangle([at(e["frame"]) - 3, y - 6, at(e["frame"]) + 3, y + 70], fill=RED)
        d.line([at(frame + 1), top + 2, at(frame + 1), top + 256], fill=(255, 255, 255), width=3)

    def caption(self, e):
        who = f"{self.names[e['tracker']]}: "
        if e["event"] == "MISS":
            return who + f"MISS - UAV GT#{e['gt']} not matched, confirmed at frame {e['frame']}"
        return who + f"ID SWITCH - UAV GT#{e['gt']}: ID {e['old']} -> {e['new']}, confirmed at frame {e['frame']}"

    def draw(self, frame, paused):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        base = read_image(self.images[frame - 1])
        now = [e for e in self.events if e["frame"] == frame] if paused else []
        for k, t in enumerate(self.tr):
            past = [e for e in self.events if e["tracker"] == t and (e["frame"] < frame or (paused and e["frame"] == frame))]
            hit = any(e["tracker"] == t for e in now)
            m, s = (sum(e["event"] == x for e in past) for x in ("MISS", "ID SWITCH"))
            d.text((k * 640 + 16, 8), self.names[t], fill=INK, font=font(32, True))
            d.text((k * 640 + 16, 46), f"misses: {m}   ID switches: {s}", fill=RED if hit else DIM, font=font(24, hit))
            p = self.panel(t, frame, base, hit)
            im.paste(p, (k * 640, TITLE + (PANEL - p.size[1]) // 2))
            if hit:
                d.rectangle([k * 640 + 2, TITLE + 2, k * 640 + 637, TITLE + PANEL - 3], outline=RED, width=8)
            elif k:
                d.line([k * 640, TITLE, k * 640, TITLE + PANEL], fill=BG, width=2)
        for k, e in enumerate(now[:3]):
            d.text((40, TITLE + PANEL + 8 + 36 * k), self.caption(e), fill=INK, font=font(28, True))
        if not now:
            d.text((40, TITLE + PANEL + 44), f"frame {frame}", fill=DIM, font=font(24))
        top = TITLE + PANEL + CAPTION
        self.bars(d, frame, top)
        y = top + BARS + 12
        d.text((40, y), "colour = track ID, empty = not matched, red tick = confirmed event, checked every 20 frames. White box = label.", fill=DIM, font=font(22))
        d.text((40, y + 32), f"Selected 15-s example (seq {self.seq}, {self.camera.upper()}, frames {self.start}-{self.end}) - see full metrics", fill=INK, font=font(24))
        return im

    def frames(self):
        stops = {e["frame"] for e in self.events}
        for f in range(self.start, self.end + 1):
            if f in stops:
                yield from [(f, True)] * PAUSE
            yield f, False


def ffmpeg():
    found = [str(p) for p in sorted((WORK / "ffmpeg").glob("**/ffmpeg.exe"))] or [shutil.which("ffmpeg")]
    if not found[0]:
        raise SystemExit(f"STOP: ffmpeg.exe not found in {WORK / 'ffmpeg'} or on the PATH")
    return found[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--camera", required=True)
    ap.add_argument("--seq", required=True)
    ap.add_argument("--start", type=int, required=True)
    ap.add_argument("--gt", type=int, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--stills", action="store_true", help="only the bars, the events and stills of the pauses")
    a = ap.parse_args()
    clip = Clip(a.out, a.camera, a.seq, a.start, a.gt)
    folder = a.out / "side_by_side" / a.name
    folder.mkdir(parents=True, exist_ok=True)
    order = list(clip.frames())
    if len(order) != TOTAL:
        raise SystemExit(f"STOP: {len(order)} frames instead of {TOTAL}")
    with open(folder / "events.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "tracker", "event", "label_id", "old_id", "new_id", "x", "y", "w", "h"])
        w.writerows([[e["frame"], e["tracker"], e["event"], e["gt"], e["old"], e["new"], *e["box"]] for e in clip.events])
    (folder / "clip.json").write_text(json.dumps({"camera": a.camera, "sequence": a.seq, "start": clip.start, "end": clip.end, "label_id": a.gt, "events": len(clip.events),
                                                  "zoom_corner": clip.choice["corner"], "zoom_box": clip.inset, "zoom_covered_frames": clip.choice["covered_frames"]}, indent=1))
    clip.draw(clip.end, False).crop((0, TITLE + PANEL + CAPTION, W, H)).save(folder / "bars.png")
    stops = sorted({e["frame"] for e in clip.events})
    for f in stops:
        clip.draw(f, True).save(folder / f"still_{f}.png")
    clip.draw(clip.start + 10, False).save(folder / "still_start.png")
    if a.stills:
        return
    video = folder / f"{a.name}.mp4"
    p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "4", "-preset", "medium", "-bf", "0", "-movflags", "+faststart", str(video)],
                         stdin=subprocess.PIPE)
    cached = None
    for key in order:
        if cached is None or cached[0] != key:
            cached = (key, clip.draw(*key).tobytes())
        p.stdin.write(cached[1])
    p.stdin.close()
    if p.wait():
        raise SystemExit("STOP: ffmpeg failed")
    print(video)


if __name__ == "__main__":
    main()
