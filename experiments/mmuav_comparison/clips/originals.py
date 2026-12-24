"""Clean original video for every side-by-side comparison, then a check of every frame.

  python originals.py render | check

Same sequence, camera and frame range as the clip.json beside the comparison, 30 frames per second,
no pauses, nothing drawn. The picture is only enlarged to a height of 1080 in its own proportions:
colour 640x360 -> 1920x1080, thermal 640x512 -> 1350x1080. An existing file is never overwritten.
"""
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

WORK = Path("D:/mmuav_work")
BIN = next((WORK / "ffmpeg").glob("*/bin"))
NEAR = 5
LIMIT = 8           # real videos stay at 6 or less; small text gives 23 or more


def clips():
    return sorted((p.parent for p in (WORK / "outputs").glob("*/side_by_side/**/clip.json")), key=lambda p: p.name)


def job(folder):
    c = json.loads((folder / "clip.json").read_text())
    src = WORK / "data/MMMUAV/test" / c["sequence"] / f"{c['camera']}_frame"
    return c, [src / f"{f:04d}.jpg" for f in range(c["start"], c["end"] + 1)], folder / f"{folder.name}_original.mp4"


def render(folder):
    c, paths, out = job(folder)
    if out.exists():
        return f"{out} exists, left as it is"
    h, w = cv2.imread(str(paths[0])).shape[:2]
    size = (w * 1080 // h, 1080)
    p = subprocess.Popen([str(BIN / "ffmpeg.exe"), "-n", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
                          "-r", "30", "-i", "-", "-c:v", "libx264", "-threads", "4", "-pix_fmt", "yuv420p", "-crf", "4", "-preset", "medium",
                          "-bf", "0", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
    for q in paths:
        p.stdin.write(cv2.resize(cv2.imread(str(q)), size, interpolation=cv2.INTER_CUBIC)[..., ::-1].tobytes())
    p.stdin.close()
    return f"{out} {'written' if p.wait() == 0 else 'FAILED'}"


def luma(im):
    return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)


def compare(im, i, src):
    """best matching source index near i, and the largest 6x6 block difference to source i in the video picture"""
    back = cv2.resize(im, (src[i].shape[1], src[i].shape[0]), interpolation=cv2.INTER_AREA)
    g = luma(back)
    near = range(max(i - NEAR, 0), min(i + NEAR + 1, len(src)))
    err = {k: float(np.abs(g - luma(src[k])).mean()) for k in near}
    best = i if err[i] <= min(err.values()) else min(err, key=err.get)
    want = cv2.resize(src[i], (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC)     # exactly what was sent to the encoder
    d = cv2.absdiff(im, want)                                                                # full size, each colour channel on its own
    block = cv2.resize(d, (d.shape[1] // 6, d.shape[0] // 6), interpolation=cv2.INTER_AREA).max()
    return best, float(block), min((e for k, e in err.items() if k != i)) / max(err[i], 1e-6)


def check(folder):
    c, paths, out = job(folder)
    src, bad, blocks, margin = [cv2.imread(str(p)) for p in paths], [], [], []
    saved = WORK / "outputs/extra/clip_source_frames" / folder.name
    bad += [f"saved copy of {p.name} differs" for p in paths if (saved / p.name).read_bytes() != p.read_bytes()]
    s = json.loads(subprocess.run([str(BIN / "ffprobe.exe"), "-v", "error", "-count_frames", "-show_entries",
                                   "stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames,duration", "-of", "json", str(out)],
                                  capture_output=True, text=True, check=True).stdout)["streams"]
    v, (h, w) = s[0], src[0].shape[:2]
    want = {"codec_name": "h264", "pix_fmt": "yuv420p", "height": 1080, "width": w * 1080 // h, "r_frame_rate": "30/1", "nb_read_frames": str(len(paths))}
    bad += [f"{k} is {v[k]}, expected {x}" for k, x in want.items() if v[k] != x]
    if len(s) != 1 or v["width"] * h != v["height"] * w or abs(float(v["duration"]) - len(paths) / 30) > 0.01:
        bad.append("streams, proportions or duration wrong")
    cap, order = cv2.VideoCapture(str(out)), []
    for i in range(len(paths)):
        ok, im = cap.read()
        if not ok:
            bad.append(f"video ends at frame {i}")
            break
        best, block, m = compare(im, i, src)
        order.append(c["start"] + best)
        blocks.append(block)
        margin.append(m)
        if best != i or block > LIMIT:
            bad.append(f"video frame {i}: source {c['start'] + best}, expected {c['start'] + i}; largest block difference {block:.1f}")
        if i == len(paths) // 2:            # the check itself must notice a small text and a wrong frame
            t = im.copy()
            cv2.putText(t, "1", (w, 500), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (233, 180, 86), 2)
            seen = compare(t, i, src)[1], compare(cv2.resize(src[i + 1], (im.shape[1], 1080), interpolation=cv2.INTER_CUBIC), i, src)[0]
            if seen[0] <= 2 * max(LIMIT, block) or seen[1] != i + 1:
                bad.append(f"the self-test did not notice the changes: {seen}")
    if cap.read()[0]:
        bad.append("more frames than expected")
    return (f"{out.name}: sequence {c['sequence']} {c['camera']}, {len(order)} frames, source {order[0]}-{order[-1]} in order, {float(v['duration']):.3f} s, "
            f"{v['codec_name']} {v['width']}x{v['height']} 30 fps; largest 6x6 block difference {max(blocks):.2f} of 255; neighbouring frame fits at least "
            f"{min(margin):.2f} times worse; self-test noticed text ({seen[0]:.0f}) and wrong frame; " + ("ALL OK" if not bad else f"{len(bad)} PROBLEMS\n   " + "\n   ".join(bad[:12])))


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool:
        print("\n".join(pool.map({"render": render, "check": check}[sys.argv[1]], clips())))
