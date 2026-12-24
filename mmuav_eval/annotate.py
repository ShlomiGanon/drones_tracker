"""Annotated video of one tracker for every sequence and camera. Finished videos are skipped.

  python -m mmuav_eval.annotate --out DIR [--fixed-list N] [--workers 4] [--trackers a,b,c]

Coloured box and number = track. White box = label, only on labelled frames.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import cv2

from .clip import COLOURS, ffmpeg, full_boxes
from .common import CAMERAS, fixed_list, write_json
from .events import boxes_by_frame, label_file, main_trackers
from .run import expected_length, track_file
from .sequences import images, load_sequence
from .tables import trackers

HEAD = 32           # strip above the picture for the text


def video_file(out, slug, camera, name):
    return out / slug / "videos" / camera / f"{name}.mp4"


def frame_count(path):
    r = subprocess.run([str(Path(ffmpeg()).with_name("ffprobe.exe")), "-v", "error", "-show_entries", "stream=nb_frames", "-of", "json", str(path)],
                       capture_output=True, text=True)
    return int(json.loads(r.stdout)["streams"][0]["nb_frames"]) if r.returncode == 0 else 0


def render(out, slug, title, camera, name):
    cv2.setNumThreads(1)
    return draw_video(load_sequence(name).frames[camera], full_boxes(track_file(out, slug, camera, name)),
                      boxes_by_frame(label_file(camera, name), labels=True), video_file(out, slug, camera, name), f"{title}   seq {name} {camera.upper()}")


def draw_video(paths, tracks, labels, target, title, fps=30):
    """Draw every track on every image and write one MP4 with the same number of frames."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp, p = target.with_suffix(".part.mp4"), None
    for f, (img,) in enumerate(images(paths, ahead=8, threads=1), 1):
        img = cv2.copyMakeBorder(img, HEAD, 0, 0, 0, cv2.BORDER_CONSTANT, value=(24, 20, 18))
        for _, x, y, w, h in labels.get(f, []):
            cv2.rectangle(img, (round(x) - 3, round(y) - 3 + HEAD), (round(x + w) + 3, round(y + h) + 3 + HEAD), (255, 255, 255), 1)
        for i, x, y, w, h in tracks.get(f, []):
            c = COLOURS[i % len(COLOURS)][::-1]
            cv2.rectangle(img, (round(x), round(y) + HEAD), (round(x + w), round(y + h) + HEAD), c, 1)
            at = (round(x), max(round(y) - 5, 10) + HEAD)
            cv2.putText(img, str(i), at, cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(img, str(i), at, cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA)
        cv2.putText(img, f"{title}   frame {f}", (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (240, 240, 240), 1, cv2.LINE_AA)
        if p is None:
            h, w = img.shape[:2]
            p = subprocess.Popen([ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                                  "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264", "-threads", "2", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast", str(tmp)], stdin=subprocess.PIPE)
        p.stdin.write(img.tobytes())
    p.stdin.close()
    if p.wait() or f != len(paths) or frame_count(tmp) != f:
        raise RuntimeError(f"{target.name}: the video is not complete")
    os.replace(tmp, target)
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fixed-list", type=int, default=40)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--trackers", default=",".join(main_trackers()))
    a = ap.parse_args()
    a.out, names, title = a.out.resolve(), fixed_list(a.fixed_list), {t: n for t, (n, _) in trackers().items()}
    jobs = [(t, c, n) for n in names for t in a.trackers.split(",") for c in CAMERAS]
    todo = [j for j in jobs if not video_file(a.out, *j).exists()]
    total, left = (sum(expected_length(n) for _, _, n in x) for x in (jobs, todo))
    start, done, failures = time.time(), 0, []
    with ProcessPoolExecutor(a.workers) as pool:
        run = {pool.submit(render, a.out, t, title[t], c, n): (t, c, n) for t, c, n in todo}
        for k, r in enumerate(as_completed(run), 1):
            try:
                done += r.result()
            except Exception as err:
                failures.append(" ".join(run[r]))
                print(f"FAILED {run[r]}: {err}", flush=True)
            write_json(a.out / "progress_videos.json", {
                "stage": "videos", "done": total - left + done, "total": total, "percent": round(100 * (total - left + done) / total, 1),
                "seconds_left": round((left - done) / max(done, 1) * (time.time() - start)), "videos_done": len(jobs) - len(todo) + k - len(failures),
                "videos": len(jobs), "failures": failures})
    print(f"{len(jobs) - len(todo) + len(run) - len(failures)} of {len(jobs)} videos ready, {len(failures)} failures")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
