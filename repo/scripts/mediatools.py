"""Video probing, frame extraction and synchronisation (ffmpeg / ffprobe).

All calls pass arguments as lists (Unicode-safe on Windows). If a tool cannot
read a non-ASCII path, the input is first copied to an ASCII name
(ensure_readable); this fallback is kept even where it is not needed.
"""
import json
import os
import re
import shutil
import subprocess
from fractions import Fraction
from pathlib import Path

VIDEO_EXT = (".mp4", ".avi", ".mov", ".mkv")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
MAX_DURATION_DIFF_S = 2.0
LONG_VIDEO_S = 10 * 60


class MediaError(RuntimeError):
    pass


def _which(name):
    p = shutil.which(name)
    if p:
        return p
    for c in (
        # the copy that START.bat downloads into <project>/tools/ffmpeg
        Path(__file__).resolve().parent.parent.parent / "tools" / "ffmpeg" / f"{name}.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / f"{name}.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "ffmpeg" / "bin" / f"{name}.exe",
        Path(r"C:\ffmpeg\bin") / f"{name}.exe",
    ):
        if c.is_file():
            return str(c)
    return None


def ffmpeg_exe():
    return _which("ffmpeg")


def ffprobe_exe():
    return _which("ffprobe")


def require_ffmpeg():
    a, b = ffmpeg_exe(), ffprobe_exe()
    if not a or not b:
        raise MediaError("ffmpeg/ffprobe not found. Run START.bat and click 'Check / Repair Setup' to install it.")
    return a, b


def _run(cmd, timeout=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def is_ascii(s):
    try:
        str(s).encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


# ------------------------------------------------------------------ probing
def _fps(s):
    try:
        f = Fraction(s)
        return float(f) if f > 0 else None
    except (ValueError, ZeroDivisionError, TypeError):
        return None


def probe_video(path):
    """-> dict(width, height, display_w, display_h, rotation, fps, frames, duration)."""
    _, ffprobe = require_ffmpeg()
    cmd = [ffprobe, "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,duration:"
                            "stream_side_data=rotation:stream_tags=rotate:format=duration",
           "-of", "json", str(path)]
    r = _run(cmd, timeout=120)
    if r.returncode != 0:
        raise MediaError(f"ffprobe cannot read {path}: {r.stderr.strip()[:300]}")
    data = json.loads(r.stdout or "{}")
    streams = data.get("streams") or []
    if not streams:
        raise MediaError(f"no video stream in {path}")
    s = streams[0]
    w, h = int(s.get("width") or 0), int(s.get("height") or 0)
    if not w or not h:
        raise MediaError(f"unknown resolution for {path}")
    fps = _fps(s.get("avg_frame_rate")) or _fps(s.get("r_frame_rate"))
    if not fps:
        raise MediaError(f"unknown frame rate for {path}")
    duration = None
    for v in (s.get("duration"), (data.get("format") or {}).get("duration")):
        try:
            duration = float(v)
            break
        except (TypeError, ValueError):
            continue
    frames = None
    try:
        frames = int(s.get("nb_frames"))
    except (TypeError, ValueError):
        pass
    if not frames:
        r2 = _run([ffprobe, "-v", "error", "-select_streams", "v:0", "-count_packets",
                   "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)], timeout=600)
        try:
            frames = int(r2.stdout.strip().split(",")[0])
        except ValueError:
            frames = int(round((duration or 0) * fps))
    if duration is None:
        duration = frames / fps
    rot = 0
    for sd in s.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                rot = int(float(sd["rotation"]))
            except (TypeError, ValueError):
                pass
    if not rot:
        try:
            rot = int((s.get("tags") or {}).get("rotate", 0))
        except (TypeError, ValueError):
            rot = 0
    dw, dh = (h, w) if abs(rot) % 180 == 90 else (w, h)
    return {"kind": "video", "width": w, "height": h, "display_w": dw, "display_h": dh, "rotation": rot,
            "fps": fps, "frames": frames, "duration": duration}


def read_image_size(path):
    """Unicode-safe image size (np.fromfile + cv2.imdecode)."""
    import cv2
    import numpy as np

    buf = np.fromfile(str(path), dtype=np.uint8)
    im = cv2.imdecode(buf, cv2.IMREAD_COLOR) if buf.size else None
    if im is None:
        raise MediaError(f"cannot read image {path}")
    return im.shape[1], im.shape[0]


def list_images(folder):
    files = [p for p in Path(folder).iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT]
    return sorted(files, key=lambda p: natural_key(p.name))


def probe_folder(folder, fps):
    files = list_images(folder)
    if not files:
        raise MediaError(f"no images ({', '.join(IMAGE_EXT)}) in folder {folder}")
    w, h = read_image_size(files[0])
    return {"kind": "folder", "width": w, "height": h, "display_w": w, "display_h": h, "rotation": 0,
            "fps": fps, "frames": len(files), "duration": len(files) / fps, "files": files}


def opencv_can_read_path(path):
    """True if cv2.VideoCapture opens this path directly (non-ASCII test)."""
    import cv2

    cap = cv2.VideoCapture(str(path))
    ok = cap.isOpened() and cap.read()[0]
    cap.release()
    return bool(ok)


def ensure_readable(path, scratch_dir_factory, log=print):
    """Return (path_to_use, probe). If ffprobe (or OpenCV, for non-ASCII paths)
    fails on the original path, copy the file to an ASCII name and retry."""
    path = Path(path)
    try:
        info = probe_video(path)
        if is_ascii(path) or opencv_can_read_path(path):
            return path, info, None
        log(f"note: OpenCV cannot open the non-ASCII path {path}; using an ASCII copy")
    except MediaError as e:
        if is_ascii(path):
            raise
        log(f"note: ffprobe failed on the non-ASCII path ({e}); using an ASCII copy")
    scratch = Path(scratch_dir_factory())
    scratch.mkdir(parents=True, exist_ok=True)
    n = 1
    while (scratch / f"input_{n}{path.suffix.lower()}").exists():
        n += 1
    dst = scratch / f"input_{n}{path.suffix.lower()}"
    shutil.copy2(path, dst)
    return dst, probe_video(dst), dst


# ------------------------------------------------------------------ extraction
def extract_frames(video, out_dir, fps, max_frames=None, log=print):
    """All frames at the given fps -> out_dir\\%06d.jpg (1-based)."""
    ffmpeg, _ = require_ffmpeg()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-i", str(video),
           "-vf", f"fps={fps:.6f}", "-q:v", "2", "-start_number", "1"]
    if max_frames:
        cmd += ["-frames:v", str(int(max_frames))]
    cmd.append(str(out_dir / "%06d.jpg"))
    r = _run(cmd)
    if r.returncode != 0:
        raise MediaError(f"ffmpeg failed on {video}: {r.stderr.strip()[:500]}")
    n = len([p for p in out_dir.iterdir() if p.suffix == ".jpg"])
    if n == 0:
        raise MediaError(f"ffmpeg produced no frames from {video}")
    return n


def stage_folder(files, out_dir, max_frames=None):
    """Event image folder -> out_dir\\%06d.jpg in natural order (hard links;
    OpenCV decodes by content, so a .png under a .jpg name still reads)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = files[:max_frames] if max_frames else files
    for i, f in enumerate(files, 1):
        dst = out_dir / f"{i:06d}.jpg"
        try:
            os.link(f, dst)
        except OSError:
            shutil.copy2(f, dst)
    return len(files)


def trim_to(out_dir, n):
    """Delete frames numbered above n."""
    removed = 0
    for p in Path(out_dir).iterdir():
        if p.suffix == ".jpg" and p.stem.isdigit() and int(p.stem) > n:
            p.unlink()
            removed += 1
    return removed


def check_sync(infos):
    """infos: {stream: probe}. Returns (ok, max_diff_s, message)."""
    d = {k: v["duration"] for k, v in infos.items()}
    if len(d) < 2:
        return True, 0.0, ""
    diff = max(d.values()) - min(d.values())
    parts = ", ".join(f"{k} {v:.2f} s ({infos[k]['frames']} frames)" for k, v in d.items())
    if diff > MAX_DURATION_DIFF_S:
        return False, diff, (f"durations differ by {diff:.2f} s (> {MAX_DURATION_DIFF_S:.0f} s): {parts}. "
                             "These are probably not the same recording; nothing was created.")
    if diff > 0:
        return True, diff, f"durations differ by {diff:.2f} s: {parts}; all streams are trimmed to the shortest"
    return True, 0.0, ""


def make_video(frames_dir, out_file, fps, log=print):
    """Drawn frames (%06d.jpg) -> H.264 mp4 (mpeg4 if libx264 is missing)."""
    ffmpeg, _ = require_ffmpeg()
    base = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-framerate", f"{fps:.6f}",
            "-start_number", "1", "-i", str(Path(frames_dir) / "%06d.jpg"),
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-pix_fmt", "yuv420p"]
    for codec in (["-c:v", "libx264", "-crf", "20", "-preset", "veryfast"], ["-c:v", "mpeg4", "-q:v", "3"]):
        r = _run(base + codec + [str(out_file)])
        if r.returncode == 0 and Path(out_file).is_file():
            return codec[1]
        log(f"note: {codec[1]} encoding failed: {r.stderr.strip()[:200]}")
    raise MediaError(f"could not build video {out_file}")


def fmt_duration(s):
    s = float(s)
    m, sec = divmod(s, 60)
    h, m = divmod(int(m), 60)
    return f"{h:d}:{m:02d}:{sec:05.2f}" if h else f"{m:d}:{sec:05.2f}"


def _cli():
    """python scripts\\mediatools.py  -> report where ffmpeg/ffprobe are (exit 1 if missing)."""
    a, b = ffmpeg_exe(), ffprobe_exe()
    print(f"  ffmpeg: {a or 'NOT FOUND'}")
    print(f"  ffprobe: {b or 'NOT FOUND'}")
    return 0 if a and b else 1


if __name__ == "__main__":
    raise SystemExit(_cli())
