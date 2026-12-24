"""Run MMA-SORT on picked folders or videos, with all systems on or with some switched off.

  python -m mmuav_eval.custom systems --json
  python -m mmuav_eval.custom plan --input-list FILE [--systems KF,AREID,MREID,A1,A2,A3,TB] [--json]
  python -m mmuav_eval.custom run  --input-list FILE [--systems ...]

FILE is UTF-8 text, one entry per line:
  folder=PATH     a sequence folder (rgb_frame, ir_frame, event_frame) or a folder of such folders
  rgb=PATH        a video; ir=PATH and event=PATH on the next lines belong to it and are optional

Such a run is never part of REPORT.md.
"""
import argparse
import functools
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from .common import CAMERAS, LABEL_STEP, OUTPUTS, REPO, ROOT, WORK, write_json
from .mmasort.systems import LOCKED, SWITCHES, SYSTEMS, Refused, label, resolve

FOLDERS = {"rgb": "rgb_frame", "ir": "ir_frame", "event": "event_frame"}
IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".bmp")
SLUG = "mmasort"
NO_SCORES = "NO SCORES - no ground-truth labels for this video"


@dataclass
class Item:
    name: str
    sources: dict               # camera -> folder with images, or video file
    frames: int = 0
    fps: float = 30.0
    problem: str = ""
    count: dict = field(default_factory=dict)

    @property
    def cameras(self):
        return [c for c in ("rgb", "ir", "event") if c in self.sources]


def output_root():
    return OUTPUTS if OUTPUTS.is_dir() else ROOT / "data" / "output"


def temp_root():
    d = WORK / "temp" if (WORK / "temp").is_dir() else ROOT / "data" / "work"
    d.mkdir(parents=True, exist_ok=True)
    return d


def natural(path):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", path.name)]


def image_files(folder):
    return sorted((p for p in Path(folder).iterdir() if p.suffix.lower() in IMAGE_TYPES), key=natural)


# ---------------------------------------------------------------- what was picked
def read_list(path):
    items, folders = [], []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        kind, _, value = line.partition("=")
        kind, value = kind.strip().lower(), value.strip()
        if not value or kind not in ("folder", *FOLDERS):
            raise Refused(f"Cannot read this line of the input list: {line}")
        p = Path(value)
        if kind == "folder":
            if not p.is_dir():
                raise Refused(f"Folder not found: {p}")
            folders.append(p.resolve())
        elif not p.is_file():
            raise Refused(f"File not found: {p}")
        elif kind == "rgb":
            items.append(Item(p.stem, {"rgb": p.resolve()}))
        elif not items or kind in items[-1].sources:
            raise Refused(f"{kind.upper()} needs its own RGB video on a line before it. There is no IR-only mode.")
        else:
            items[-1].sources[kind] = p.resolve()
    for f in folders:
        single = any((f / d).is_dir() for d in FOLDERS.values())
        found = [f] if single else sorted((d for d in f.iterdir() if d.is_dir() and any((d / x).is_dir() for x in FOLDERS.values())), key=natural)
        if not found:
            raise Refused(f"No sequence was found in {f}.\nA sequence folder contains the folders rgb_frame, ir_frame and event_frame.")
        items += [Item(d.name, {c: d / x for c, x in FOLDERS.items() if (d / x).is_dir()}) for d in found]
    if not items:
        raise Refused("Nothing was picked.")
    used = set()
    for it in items:
        base = re.sub(r"[^A-Za-z0-9-]+", "_", it.name).strip("_") or "video"
        name, n = base, 2
        while name.lower() in used:
            name, n = f"{base}_{n}", n + 1
        used.add(name.lower())
        it.name = name
        inspect(it)
    return items


def probe(video):
    from .clip import ffmpeg
    r = subprocess.run([str(Path(ffmpeg()).with_name("ffprobe.exe")), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets,avg_frame_rate", "-of", "json", str(video)], capture_output=True)
    streams = json.loads(r.stdout or b"{}").get("streams") or []
    if r.returncode or not streams or not int(streams[0].get("nb_read_packets", 0)):
        raise Refused(f"cannot read the video {video.name}")
    a, b = map(int, streams[0]["avg_frame_rate"].split("/"))
    return int(streams[0]["nb_read_packets"]), a / b if a and b else 30.0


def inspect(it):
    if "rgb" not in it.sources:
        it.problem = "there is no RGB input; the detector needs it"
        return
    try:
        for c, src in it.sources.items():
            if src.is_dir():
                it.count[c] = len(image_files(src))
            else:
                it.count[c], fps = probe(src)
                it.fps = fps if c == "rgb" else it.fps
    except Refused as err:
        it.problem = str(err)
        return
    it.frames = it.count["rgb"]
    if len(set(it.count.values())) != 1 or not it.frames:
        it.problem = "the cameras do not have the same number of frames: " + ", ".join(f"{c.upper()} {n}" for c, n in it.count.items())


# ---------------------------------------------------------------- plan
def speed_file():
    return output_root() / "speed.json"


def speeds():
    try:
        return json.loads(speed_file().read_text())
    except (OSError, ValueError):
        return {}


def estimate(items):
    """Text with the expected time, only from a speed that was measured on this computer."""
    speed = speeds()
    keys = {f"{'ir' in i.sources}-{'event' in i.sources}" for i in items}
    if not items or not keys <= set(speed):
        return "not measured yet"
    sec = sum(i.frames * speed[f"{'ir' in i.sources}-{'event' in i.sources}"] for i in items)
    return f"about {max(1, round(sec / 60))} min"


def make_plan(items, wanted):
    good = [i for i in items if not i.problem]
    on, notes, seen = {}, [], set()
    for i in good:
        on[i.name], n = resolve(wanted, "event" in i.sources)
        for t in n:
            if t not in seen:
                seen.add(t)
                notes.append(t)
    if not good:
        raise Refused("Nothing can run:\n" + "\n".join(f"{i.name}: {i.problem}" for i in items))
    asked = resolve(wanted, True)[0]
    out = output_root() / f"{time.strftime('%Y%m%d-%H%M')}_run_{label(asked)}"
    n, base = 2, out
    while out.exists():
        out, n = Path(f"{base}_{n}"), n + 1
    lines = ["Systems ON:  " + ", ".join(LOCKED + asked), "Systems OFF: " + (", ".join(s for s in SWITCHES if s not in asked) or "none")]
    lines += notes + [""]
    lines += [f"{i.name}: {i.frames} frames, " + " + ".join(c.upper() if c != "event" else "Event" for c in i.cameras) if not i.problem
              else f"SKIPPED {i.name}: {i.problem}" for i in items[:12]]
    if len(items) > 12:
        lines.append(f"... and {len(items) - 12} more")
    lines += ["", f"Items: {len(good)}, frames: {sum(i.frames for i in good)}", f"Time: {estimate(good)}", f"Results: {out}"]
    return {"on": on, "asked": asked, "out": out, "text": "\n".join(lines), "good": good}


# ---------------------------------------------------------------- run
def staged(it, temp):
    """camera -> image files. Folders are read where they are; videos are decoded into temp."""
    from .clip import ffmpeg
    files = {}
    for c, src in it.sources.items():
        if src.is_dir():
            files[c] = image_files(src)
            if not str(src).isascii():          # OpenCV cannot open such paths
                (temp / c).mkdir()
                files[c] = [Path(shutil.copyfile(p, temp / c / f"{k:06d}{p.suffix.lower()}")) for k, p in enumerate(files[c], 1)]
        else:
            (temp / c).mkdir()
            r = subprocess.run([ffmpeg(), "-loglevel", "error", "-i", str(src), "-map", "0:v:0", "-fps_mode", "passthrough", "-q:v", "2",
                                str(temp / c / "%06d.jpg")], capture_output=True)
            files[c] = image_files(temp / c)
            if r.returncode:
                raise RuntimeError(f"cannot decode {src.name}: {r.stderr.decode(errors='replace')[-300:]}")
    n = {c: len(v) for c, v in files.items()}
    if len(set(n.values())) != 1:
        raise RuntimeError(f"the cameras do not have the same number of frames after decoding: {n}")
    return files


class Progress:
    def __init__(self, total):
        self.total, self.done, self.last, self.start = total, 0, -1, time.time()

    def add(self, n):
        self.done += n
        p = int(100 * self.done / self.total)
        if p // 10 > self.last:
            self.last = p // 10
            left = (time.time() - self.start) * (self.total - self.done) / max(self.done, 1)
            print(f"  {p}% done, about {left / 60:.1f} min left", flush=True)


def label_info(name, camera, n, size):
    """The toolkit folder when this is one of its test sequences: same name, length and image size."""
    places = [*(WORK / "toolkit").glob("MM-UAV-Evaluation-ToolKit-*"), REPO / "evaluation"]
    for p in places:
        ini = p / "data" / "gt" / "MMMUAV" / f"MMMUAV{camera}-test" / name / "seqinfo.ini"
        if ini.is_file():
            v = dict(x.split("=", 1) for x in ini.read_text().split() if "=" in x)
            if (int(v["seqLength"]), int(v["imWidth"]), int(v["imHeight"])) == (n, *size):
                return p
    return None


def score(out, name, camera, toolkit):
    from . import score as sc
    sc.toolkit_dir = lambda: toolkit
    raw = sc.evaluate_part((str(out), SLUG, f"tracks_scored/{camera}", camera, [name]))
    return {k: round(v, 3) for k, v in sc.flat(sc.combine(raw, [name])).items()}


def run(plan, videos=True):
    import torch
    from . import authors
    from .adapters.base import LINE, track_rows
    from .annotate import draw_video
    from .clip import full_boxes
    from .detect import Detector
    from .events import boxes_by_frame
    from .run import keep_labelled, track_file
    from .sequences import images

    out, items = plan["out"].resolve(), plan["good"]
    if not torch.cuda.is_available():
        print("  No NVIDIA graphics card was found. This run uses the processor and is much slower.")
        authors.settings = functools.partial(authors.settings, device="cpu")
    out.mkdir(parents=True)
    summary = {"tracker": "MMA-SORT", "systems": plan["asked"], "locked": LOCKED, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "items": {}}
    detector = Detector()
    _, args = authors.settings()
    from .mmasort.tracker import make_tracker
    from tracker.ma_sort2_event import MASORT2
    from tracker.ma_sort_event import MASORT
    failed = 0
    for k, it in enumerate(items, 1):
        print(f"\n[{k} of {len(items)}] {it.name}: {it.frames} frames", flush=True)
        info = summary["items"][it.name] = {"sources": {c: str(p) for c, p in it.sources.items()}, "frames": it.frames, "systems": plan["on"][it.name]}
        temp, start = Path(tempfile.mkdtemp(prefix="run_", dir=temp_root())), time.time()
        try:
            files, on = staged(it, temp), plan["on"][it.name]
            n, cams = len(files["rgb"]), [c for c in CAMERAS if c in files]
            steps = Progress(n * (1 + len(cams) + (len(cams) if videos else 0)))
            boxes, size = {c: [] for c in cams}, {}
            for rgb, ir in images(files["rgb"], files.get("ir", files["rgb"])):     # without IR the second input is a copy of RGB
                res = detector.predictor.inference(rgb, ir, detector.timer)
                for c, o, i, img in zip(CAMERAS, res[:2], res[2:], (rgb, ir)):
                    if c in cams:
                        boxes[c].append(detector.boxes(o, i))
                        size[c] = (img.shape[1], img.shape[0])
                steps.add(1)
            for c in cams:
                if set(on) == set(SWITCHES):
                    tracker = {"rgb": MASORT, "ir": MASORT2}[c](args, frame_rate=30)        # the authors' own classes
                else:
                    tracker = make_tracker(c, args, on)
                rows, use_event = [], "MREID" in on
                for f, (det, imgs) in enumerate(zip(boxes[c], images(files[c], *([files["event"]] if use_event else []))), 1):
                    rows += [LINE.format(f, *r) for r in (track_rows(tracker.update(det, *imgs)) if len(det) else [])]
                    steps.add(1)
                target = track_file(out, SLUG, c, it.name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("".join(rows), encoding="ascii", newline="\n")
                info[f"{c}_tracks"] = len({r.split(",")[1] for r in rows})
                kit = label_info(it.name, c, n, size[c])
                labels = {}
                if kit:
                    keep_labelled(out, SLUG, c, it.name)
                    labels = boxes_by_frame(kit / "data" / "gt" / "MMMUAV" / f"MMMUAV{c}-test" / it.name / "gt" / "gt.txt", labels=True)
                    info[f"{c}_scores"] = score(out, it.name, c, kit)
                    write_json(out / SLUG / "metrics" / f"{it.name}_{c}.json", info[f"{c}_scores"])
                    s = info[f"{c}_scores"]
                    print(f"  {c.upper()}: HOTA {s['HOTA']:.2f}, MOTA {s['MOTA']:.2f}, IDF1 {s['IDF1']:.2f} (this sequence only)")
                else:
                    info[f"{c}_scores"] = NO_SCORES
                    print(f"  {c.upper()}: {NO_SCORES}")
                if videos:
                    draw_video(files[c], full_boxes(target), labels, out / SLUG / "videos" / c / f"{it.name}.mp4", f"MMA-SORT {label(on)}   {it.name} {c.upper()}", round(it.fps, 3))
                    steps.add(n)
            info["seconds"] = round(time.time() - start, 1)
            info["status"] = "ok"
            if n >= 300:                # a short item mostly measures the start
                write_json(speed_file(), {**speeds(), f"{'ir' in it.sources}-{'event' in it.sources}": round(info["seconds"] / n, 5)})
        except Exception as err:
            failed += 1
            info["status"] = f"failed: {err}"
            print(f"  FAILED {it.name}: {err}", flush=True)
            (out / "errors.txt").open("a", encoding="utf-8").write(f"{it.name}\n{traceback.format_exc()}\n")
        finally:
            shutil.rmtree(temp, ignore_errors=True)
            write_json(out / "run.json", summary)
    print(f"\nFinished: {len(items) - failed} of {len(items)} items.\nRESULTS={out}")
    return failed


def main():
    ap = argparse.ArgumentParser(prog="python -m mmuav_eval.custom")
    ap.add_argument("action", choices=["systems", "plan", "run"])
    ap.add_argument("--input-list")
    ap.add_argument("--systems", default=",".join(SWITCHES))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    if a.action == "systems":
        if a.json:
            print(json.dumps([{"code": c, "text": f"{c} - {t}", "locked": not free, "off": off} for c, t, free, off in SYSTEMS]))
        else:
            print("\n".join(f"{c:6}{'can be switched' if free else 'always on':17}{t}" for c, t, free, _ in SYSTEMS))
        return 0
    try:
        resolve(a.systems.split(","))
        if not a.input_list:
            raise Refused("--input-list is missing")
        p = make_plan(read_list(a.input_list), a.systems.split(","))
    except Refused as err:
        print(json.dumps({"ok": False, "text": str(err)}) if a.json else str(err))
        return 2
    if a.action == "plan":
        print(json.dumps({"ok": True, "text": p["text"]}) if a.json else p["text"])
        return 0
    print(p["text"])
    return 1 if run(p, not a.no_video) else 0


if __name__ == "__main__":
    sys.exit(main())
