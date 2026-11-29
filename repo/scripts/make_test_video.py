"""Synthetic test videos (moving dark 'drones' on a sky gradient).

    python scripts\\make_test_video.py OUT.mp4 [--kind rgb|ir|event] [--width 640] [--height 360]
                                       [--fps 30] [--seconds 3] [--folder]

--kind ir     grey thermal look (bright targets on dark sky)
--kind event  rendered-event look (white background, dark dots at moving edges)
--folder      write numbered PNG frames into the folder OUT instead of a video
Works with non-ASCII output paths (written to an ASCII temp name, then moved).
"""
import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np


def frame(kind, w, h, t, fps):
    s = t / fps
    pts = [(int(w * (0.15 + 0.08 * s)) % w, int(h * (0.30 + 0.03 * np.sin(s * 2)))),
           (int(w * (0.75 - 0.06 * s)) % w, int(h * (0.55 + 0.04 * np.cos(s * 3))))]
    if kind == "event":
        img = np.full((h, w, 3), 255, np.uint8)
        rng = np.random.default_rng(t)
        for x, y in pts:
            for _ in range(60):
                dx, dy = rng.integers(-10, 11), rng.integers(-6, 7)
                cv2.circle(img, (int(x + dx), int(y + dy)), 1, (0, 0, 0) if rng.random() < .5 else (200, 60, 30), -1)
        return img
    grad = np.linspace(200, 140, h, dtype=np.float32)[:, None]
    if kind == "ir":
        base = np.repeat((255 - grad) * 0.3, w, axis=1)
        img = cv2.cvtColor(base.astype(np.uint8), cv2.COLOR_GRAY2BGR)
        col = (235, 235, 235)
    else:
        img = np.stack([np.repeat(grad + 40, w, 1), np.repeat(grad + 10, w, 1), np.repeat(grad - 30, w, 1)], -1)
        img = np.clip(img, 0, 255).astype(np.uint8)
        col = (30, 30, 30)
    for x, y in pts:
        cv2.ellipse(img, (x, y), (9, 4), 0, 0, 360, col, -1)
        cv2.line(img, (x - 14, y - 3), (x + 14, y - 3), col, 2)
    return img


def main():
    p = argparse.ArgumentParser(description="Write a synthetic test video (or a folder of frames).")
    p.add_argument("out")
    p.add_argument("--kind", choices=["rgb", "ir", "event"], default="rgb")
    p.add_argument("--width", type=int, default=640)
    p.add_argument("--height", type=int, default=360)
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--seconds", type=float, default=3.0)
    p.add_argument("--folder", action="store_true")
    a = p.parse_args()
    n = max(1, int(round(a.fps * a.seconds)))
    out = Path(a.out)
    if a.folder:
        out.mkdir(parents=True, exist_ok=True)
        for t in range(n):
            ok, buf = cv2.imencode(".png", frame(a.kind, a.width, a.height, t, a.fps))
            buf.tofile(str(out / f"ev_{t + 1}.png"))
        print(f"wrote {n} frames to {out}")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix="mmuav_vid_")
    tmp = os.path.join(tmpdir, "v" + (out.suffix or ".mp4"))
    vw = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"mp4v"), a.fps, (a.width, a.height))
    if not vw.isOpened():
        print("ERROR: OpenCV VideoWriter could not open", tmp)
        return 1
    for t in range(n):
        vw.write(frame(a.kind, a.width, a.height, t, a.fps))
    vw.release()
    shutil.move(tmp, str(out))
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"wrote {out} ({a.width}x{a.height}, {a.fps} fps, {n} frames)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
