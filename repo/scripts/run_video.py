"""Run the authors' MMA-SORT tracker on your own video(s).

Normal use: double-click START.bat and click "Track Drones in a Video".
Run without arguments, this script opens its own selection windows
(RGB required, IR optional, EVENT optional), then a confirmation window.

Command line (advanced, from the project folder):
  .venv\\Scripts\\python.exe repo\\scripts\\run_video.py --rgb <path> [--ir <path>] [--event <video or folder>]
                [--variant defconv|stn] [--device auto|gpu|cpu] [--fp16]
                [--keep-frames] [--no-video] [--confirm] [--dry-run] [--frames-only]
  run_video.py <video> [stn]         (old form: RGB only)

A bare file name is looked up in data\\input\\.

Modes:
  RGB              IR stream = copy of RGB, blank event, no --use_event_3
  RGB + IR         real RGB + real IR, blank event, no --use_event_3
  RGB + Event      IR stream = copy of RGB, real event, --use_event_3
  RGB + IR + Event real RGB + real IR, real event, --use_event_3
There is no IR-only mode.

Output: data\\output\\<rgb name>_<mode>_<variant>\\ (never overwritten; _2, _3 ...)
"""
import argparse
import datetime as _dt
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))

from mmuav_adapter import paths, runtime  # noqa: E402
import mediatools as mt  # noqa: E402

EXIT_OK, EXIT_ERROR, EXIT_REFUSED, EXIT_CANCELLED = 0, 1, 2, 3

MODE_NOTES = {
    "rgb": "RGB only: the IR stream is a copy of RGB and the event stream is blank; accuracy may be lower than reported",
    "rgb-ir": "RGB + IR: both real streams, blank event stream (event association off)",
    "rgb-ev": "RGB + Event: the IR stream is a copy of RGB; real event frames with event association (--use_event_3)",
    "rgb-ir-ev": "RGB + IR + Event: the full tri-modal setup of the paper",
}


# ------------------------------------------------------------------ logging
class RunLog:
    """Console + run_log.txt. Lines are buffered until the log file is set."""

    def __init__(self):
        self.lines = []
        self.file = None

    def __call__(self, msg="", err=False):
        for line in str(msg).split("\n"):
            print(line, file=sys.stderr if err else sys.stdout, flush=True)
            self._write(line)

    def raw(self, line):
        sys.stdout.write(line)
        sys.stdout.flush()
        self._write(line.rstrip("\n"))

    def _write(self, line):
        if self.file:
            with open(self.file, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        else:
            self.lines.append(line)

    def attach(self, path):
        self.file = Path(path)
        with open(self.file, "a", encoding="utf-8") as f:
            for line in self.lines:
                f.write(line + "\n")
        self.lines = []


# ------------------------------------------------------------------ arguments
def make_parser():
    p = argparse.ArgumentParser(
        prog="run_video.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Run the authors' MMA-SORT tracker (MM-UAV paper) on your own video(s).\n"
            "Without arguments, selection windows open: RGB (required), IR (optional),\n"
            "EVENT (optional; rendered event frames as a video or a folder of images).\n"
            "A bare file name is looked up in data\\input\\."
        ),
        epilog=(
            "modes: rgb | rgb-ir | rgb-ev | rgb-ir-ev (there is no IR-only mode)\n"
            "output: data\\output\\<rgb name>_<mode>_<variant>\\ ; existing folders get _2, _3, ...\n"
            "old form: run_video.py <video> [stn]   (RGB only)\n"
            "full reference: ..\\docs\\README_RUN.md"
        ),
    )
    p.add_argument("legacy", nargs="*", help=argparse.SUPPRESS)
    p.add_argument("--rgb", help="RGB (normal colour) video - required")
    p.add_argument("--ir", help="IR (thermal) video - optional")
    p.add_argument("--event", help="EVENT input - optional: a video of rendered event frames or a folder of images")
    p.add_argument("--variant", choices=["defconv", "stn"], default=None, help="checkpoint (default: defconv)")
    p.add_argument("--device", choices=["auto", "gpu", "cpu"], default="auto", help="default: auto (GPU if CUDA works)")
    p.add_argument("--fp16", action="store_true", help="half precision on the GPU (faster, untested accuracy)")
    p.add_argument("--keep-frames", action="store_true", help="keep the staged frames in data\\work\\ after success")
    p.add_argument("--no-video", action="store_true", help="do not build the tracked videos (result files only)")
    p.add_argument("--confirm", action="store_true", help="show the Yes/No confirmation window in command-line mode")
    p.add_argument("--dry-run", action="store_true", help="probe and check only; create nothing")
    p.add_argument("--frames-only", action="store_true", help="extract and stage frames, then stop (no tracking)")
    p.add_argument("--weights-dir", default=None, help="weights folder (default: MMUAV_WEIGHTS_DIR or repo\\weights)")
    p.add_argument("--output-root", default=None, help="parent of the run folder (default: data\\output)")
    p.add_argument("--pick-test", nargs="+", default=None, help=argparse.SUPPRESS)
    p.add_argument("--mock-detector", action="store_true", help=argparse.SUPPRESS)
    return p


def resolve_input(p):
    if not p:
        return None
    q = Path(p)
    if not q.is_absolute() and len(q.parts) == 1 and not q.exists():
        q = paths.INPUT_DIR / q
    return q.resolve()


def parse_pick_test(items):
    d = {"rgb": None, "ir": None, "event": None}
    for it in items:
        k, _, v = it.partition("=")
        if k not in d:
            raise SystemExit(f"--pick-test: unknown key {k!r} (use rgb=, ir=, event=)")
        d[k] = v or None
    return d


# ------------------------------------------------------------------ naming
def safe_stem(stem):
    out = "".join(c if (c.isascii() and (c.isalnum() or c in "-_.")) else "_" for c in stem)
    out = "_".join(t for t in out.split("_") if t).strip("._")
    return out if any(c.isalnum() for c in out) else ""


def output_folder(out_root, rgb_path, mode, variant):
    out_root = Path(out_root)
    stem = safe_stem(Path(rgb_path).stem)
    if not stem:
        n = 1
        while any(out_root.glob(f"video_{n}_*")) if out_root.exists() else False:
            n += 1
        stem = f"video_{n}"
    base = f"{stem}_{mode}_{variant}"
    cand = out_root / base
    k = 2
    while cand.exists():
        cand = out_root / f"{base}_{k}"
        k += 1
    return cand


# ------------------------------------------------------------------ helpers
def python_for_tracker():
    return sys.executable


def estimate_disk(infos, frames, mode, keep_video=True):
    """Rough estimate: staged JPEG frames + drawn frames + videos."""
    def per_frame(i):
        return i["display_w"] * i["display_h"] * 0.25  # ~2 bits/pixel at -q:v 2

    rgb = per_frame(infos["rgb"])
    ir = per_frame(infos["ir"]) if "ir" in infos else 0
    ev = per_frame(infos["event"]) if "event" in infos else 0
    staged = frames * (rgb + ir + ev)
    drawn = frames * (rgb * 1.2 + (ir if ir else rgb) * 1.2)
    video = (frames * (rgb + ir) * 0.05) if keep_video else 0
    return staged + drawn + video


def human(n):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.1f} {u}"
        n /= 1024


def describe(name, path, info):
    if not path:
        return f"  {name:<6}: none"
    kind = "folder" if info.get("kind") == "folder" else "video"
    rot = f", rotation {info['rotation']}" if info.get("rotation") else ""
    return (f"  {name:<6}: {path}\n"
            f"          {kind}, {info['display_w']}x{info['display_h']}{rot}, {info['fps']:.3f} fps, "
            f"{info['frames']} frames, {mt.fmt_duration(info['duration'])}")


# ------------------------------------------------------------------ main flow
def main(argv=None):
    from mmuav_adapter import shims

    shims.install(filter_build_prints=False)
    args = make_parser().parse_args(argv)
    log = RunLog()

    # ---- inputs
    window_mode = False
    legacy_variant = None
    if args.legacy:
        if args.rgb:
            log("ERROR: give the RGB video either as --rgb or in the old form, not both", err=True)
            return EXIT_ERROR
        args.rgb = args.legacy[0]
        if len(args.legacy) > 1:
            lv = args.legacy[1].lower()
            if lv not in ("stn", "defconv", "def") or len(args.legacy) > 2:
                log(f"ERROR: unexpected arguments {args.legacy[1:]} (old form: run_video.py <video> [stn])", err=True)
                return EXIT_ERROR
            legacy_variant = "stn" if lv == "stn" else "defconv"
    variant = args.variant or legacy_variant or "defconv"

    ui = None
    if args.pick_test:
        window_mode = True
        sel = parse_pick_test(args.pick_test)
        if not sel["rgb"]:
            log("RGB video required: no RGB video was selected; nothing was done.", err=True)
            return EXIT_CANCELLED
    elif not args.rgb and not args.ir and not args.event:
        window_mode = True
        import pickers

        ui, method = pickers.get_ui()
        log(f"Selection windows ({method}). Inputs folder: {paths.INPUT_DIR}")
        sel = pickers.pick_inputs(paths.INPUT_DIR, ui)
        if sel is None:
            log("RGB video required: no RGB video was selected; nothing was done.", err=True)
            return EXIT_CANCELLED
    else:
        if not args.rgb:
            log("ERROR: the RGB video is required (--rgb). There is no IR-only mode.", err=True)
            return EXIT_ERROR
        sel = {"rgb": args.rgb, "ir": args.ir, "event": args.event}

    sel = {k: resolve_input(v) for k, v in sel.items()}
    for k, v in sel.items():
        if v is None:
            continue
        if k == "event" and v.is_dir():
            continue
        if not v.is_file():
            log(f"ERROR: {k.upper()} input not found: {v}", err=True)
            return EXIT_ERROR
    mode = "rgb" + ("-ir" if sel["ir"] else "") + ("-ev" if sel["event"] else "")
    use_event = sel["event"] is not None

    try:
        mt.require_ffmpeg()
    except mt.MediaError as e:
        log(f"ERROR: {e}", err=True)
        return EXIT_ERROR

    out_root = Path(args.output_root).resolve() if args.output_root else paths.OUTPUT_DIR
    work_dir = None
    work_root_existed = paths.WORK_DIR.exists()

    def scratch_factory():
        nonlocal work_dir
        if work_dir is None:
            work_dir = runtime.new_work_dir()
        return work_dir / "src"

    def drop_work_dir():
        """Undo everything created before a refusal / cancel / dry run."""
        if work_dir is not None and work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)
        if not work_root_existed and paths.WORK_DIR.exists() and not any(paths.WORK_DIR.iterdir()):
            paths.WORK_DIR.rmdir()

    # ---- probe (Unicode-safe, ASCII copy fallback)
    infos, use_paths, copies = {}, {}, []
    try:
        for k in ("rgb", "ir"):
            if sel[k]:
                p, info, copy = mt.ensure_readable(sel[k], scratch_factory, log)
                infos[k], use_paths[k] = info, p
                if copy:
                    copies.append((sel[k], copy))
        rgb_fps = infos["rgb"]["fps"]
        if sel["event"]:
            if sel["event"].is_dir():
                infos["event"] = mt.probe_folder(sel["event"], rgb_fps)
                use_paths["event"] = sel["event"]
            else:
                p, info, copy = mt.ensure_readable(sel["event"], scratch_factory, log)
                infos["event"], use_paths["event"] = info, p
                if copy:
                    copies.append((sel["event"], copy))
    except mt.MediaError as e:
        drop_work_dir()
        log(f"ERROR: {e}", err=True)
        if ui:
            ui.info("Cannot read input", str(e), error=True)
        return EXIT_ERROR

    # ---- synchronisation
    ok, diff, sync_msg = mt.check_sync(infos)
    if not ok:
        drop_work_dir()
        log(f"REFUSED: {sync_msg}", err=True)
        if ui:
            ui.info("Inputs do not match", sync_msg, error=True)
        return EXIT_REFUSED
    expected = {k: int(round(v["duration"] * rgb_fps)) if v.get("kind") == "video" else v["frames"]
                for k, v in infos.items()}
    expected["rgb"] = infos["rgb"]["frames"]
    n_frames = min(expected.values())

    # ---- warnings
    warnings = []
    ri = infos["rgb"]
    if ri["display_h"] > ri["display_w"]:
        warnings.append(f"portrait video ({ri['display_w']}x{ri['display_h']}): the detector was trained on "
                        "landscape footage; frames are letterboxed to 640x640")
    if ri["duration"] > mt.LONG_VIDEO_S:
        warnings.append(f"very long video ({mt.fmt_duration(ri['duration'])}, {ri['frames']} frames): "
                        "expect a long run and large disk use")
    if sync_msg:
        warnings.append(sync_msg + f" (rgb {expected['rgb']}"
                        + (f", ir {expected['ir']}" if "ir" in expected else "")
                        + (f", event {expected['event']}" if "event" in expected else "")
                        + f" -> {n_frames} frames)")
    for k in ("ir", "event"):
        if k in infos and infos[k].get("kind") == "video" and abs(infos[k]["fps"] - rgb_fps) > 0.01:
            warnings.append(f"{k.upper()} video is {infos[k]['fps']:.3f} fps; it is resampled to the RGB "
                            f"rate {rgb_fps:.3f} fps")
    if abs(rgb_fps - 30) > 1:
        warnings.append(f"RGB is {rgb_fps:.3f} fps; the authors' code fixes the tracker frame rate at 30 "
                        "(lost tracks are kept 240 frames)")
    for orig, copy in copies:
        warnings.append(f"non-ASCII path copied to {copy}")

    out_dir = output_folder(out_root, sel["rgb"], mode, variant)
    wdir = paths.weights_dir(args.weights_dir)
    disk = estimate_disk(infos, n_frames, mode, keep_video=not args.no_video)
    ckpt_name = {"defconv": "DefConv (deformable alignment)", "stn": "STN (spatial transformer alignment)"}[variant]

    summary = [
        "MM-UAV / MMA-SORT run",
        "Inputs:",
        describe("RGB", sel["rgb"], infos["rgb"]),
        describe("IR", sel["ir"], infos.get("ir", {})),
        describe("EVENT", sel["event"], infos.get("event", {})),
        f"Mode: {mode} - {MODE_NOTES[mode]}",
        f"Frames to track: {n_frames} at {rgb_fps:.3f} fps",
        f"Checkpoint: {ckpt_name}  ({paths.VARIANTS[variant]['ckpt']})",
        f"Device: {args.device}{'  fp16' if args.fp16 else ''}",
        f"Estimated disk use: ~{human(disk)} (staged frames are deleted after success)",
        f"Output folder: {out_dir}",
        "Warnings:" if warnings else "Warnings: none",
    ] + [f"  - {w}" for w in warnings]
    log("\n".join(summary))

    # ---- confirmation
    if (window_mode and not args.pick_test) or args.confirm:
        if ui is None:
            import pickers

            ui, _ = pickers.get_ui()
        if not ui.yesno("Start tracking?", "\n".join(summary) + "\n\nStart?"):
            drop_work_dir()
            log("Cancelled: nothing was changed.")
            return EXIT_CANCELLED

    # ---- checks that need no files: weights, staging path, authors' parser
    missing = [w for w in paths.REQUIRED_WEIGHTS if not (wdir / w).is_file()]
    if missing and not args.frames_only:
        drop_work_dir()
        log(f"ERROR: missing weight files in {wdir}: {missing}", err=True)
        return EXIT_ERROR
    probe_path = str(paths.WORK_DIR / "w1" / "test" / runtime.SEQ_NAME / "rgb_frame" / "000001.jpg")
    if probe_path.count("rgb") != 1 or not paths.is_ascii(probe_path):
        drop_work_dir()
        log(f"ERROR: the package path is not usable by the authors' code: {probe_path} "
            "(must be ASCII-only with no 'rgb' in it). Move the project to a simple folder such as C:\\drone-tracker.", err=True)
        return EXIT_ERROR
    mod = runtime.load_authors_module()
    authors_argv = runtime.build_authors_argv(paths.WORK_DIR / "w<id>", variant, use_event,
                                              runtime.resolve_device(args.device), args.fp16)
    runtime.check_flags_with_authors_parser(mod, authors_argv)
    log("Authors' flags (accepted by their parser): " + " ".join(authors_argv[2:]))

    if args.dry_run:
        drop_work_dir()
        log("DRY RUN: all checks passed; nothing was created.")
        return EXIT_OK

    # ---- staging
    started = _dt.datetime.now()
    try:
        if work_dir is None:
            work_dir = runtime.new_work_dir()
        dirs = runtime.stream_dirs(work_dir)
        log(f"Staging frames in {work_dir}")
        counts = {"rgb": mt.extract_frames(use_paths["rgb"], dirs["rgb_frame"], rgb_fps, n_frames, log)}
        if "ir" in use_paths:
            counts["ir"] = mt.extract_frames(use_paths["ir"], dirs["ir_frame"], rgb_fps, n_frames, log)
        if "event" in use_paths:
            if infos["event"].get("kind") == "folder":
                counts["event"] = mt.stage_folder(infos["event"]["files"], dirs["event_frame"], n_frames)
            else:
                counts["event"] = mt.extract_frames(use_paths["event"], dirs["event_frame"], rgb_fps, n_frames, log)
        n_final = min(counts.values())
        if len(set(counts.values())) > 1:
            log(f"note: extracted frame counts {counts}; trimming all to {n_final}")
        for k, d in (("rgb", "rgb_frame"), ("ir", "ir_frame"), ("event", "event_frame")):
            if k in counts:
                mt.trim_to(dirs[d], n_final)
        names = runtime.list_frames(dirs["rgb_frame"])
        if "ir" not in counts:
            runtime.link_folder(dirs["rgb_frame"], dirs["ir_frame"], names)
        if "event" not in counts:
            w, h = mt.read_image_size(dirs["rgb_frame"] / names[0])
            runtime.make_blank_event(dirs["event_frame"], names, w, h)
        n_staged = runtime.validate_stage(work_dir)
        log(f"Staged {n_staged} frames per stream; file lists identical in rgb_frame, ir_frame, event_frame")
    except Exception as e:
        log(f"ERROR while staging frames: {e}", err=True)
        if work_dir is not None:
            log(f"Staged files kept for inspection in {work_dir}", err=True)
            log.attach(work_dir / "run_log.txt")
        return EXIT_ERROR

    # ---- every input verified readable: create the output folder now
    out_dir.mkdir(parents=True, exist_ok=False)
    log.attach(out_dir / "run_log.txt")
    write_inputs_txt(out_dir, sel, use_paths, infos, mode, variant, use_event, rgb_fps, counts, n_staged,
                     warnings, work_dir, args, expected)

    if args.frames_only:
        log(f"FRAMES ONLY: frames staged in {work_dir} (kept). No tracking was run.")
        return EXIT_OK

    # ---- the authors' tracker (separate process; output streamed to console + log)
    authors_out = work_dir / "authors_output"
    cmd = [python_for_tracker(), "-X", "utf8", "-m", "mmuav_adapter.tracker_run", "--data-path", str(work_dir),
           "--variant", variant, "--device", args.device, "--output-root", str(authors_out),
           "--weights-dir", str(wdir)]
    if use_event:
        cmd.append("--use-event")
    if args.fp16:
        cmd.append("--fp16")
    if args.mock_detector:
        cmd.append("--mock-detector")
        log("TEST MODE: mocked detector (no real detection)")
    log("Running the authors' tracker ...")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    proc = subprocess.Popen(cmd, cwd=str(REPO), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                            text=True, encoding="utf-8", errors="replace")
    for line in proc.stdout:
        log.raw(line)
    rc = proc.wait()
    res = runtime.result_paths(authors_out, variant)
    if rc != 0 or not res["rgb_txt"].is_file():
        log(f"ERROR: the tracker failed (exit code {rc}). Staged frames kept in {work_dir}", err=True)
        if ui:
            ui.info("Tracking failed", f"See {out_dir / 'run_log.txt'}", error=True)
        return EXIT_ERROR

    # ---- results
    try:
        shutil.copy2(res["rgb_txt"], out_dir / f"tracks_rgb_{variant}.txt")
        if sel["ir"]:
            shutil.copy2(res["ir_txt"], out_dir / f"tracks_ir_{variant}.txt")
        if not args.no_video:
            streams = [("rgb", res["rgb_frames"])] + ([("ir", res["ir_frames"])] if sel["ir"] else [])
            for name, frames in streams:
                vid = out_dir / f"tracked_{name}_{variant}.mp4"
                codec = mt.make_video(frames, vid, rgb_fps, log)
                log(f"Video: {vid} ({codec})")
    except Exception as e:
        log(f"ERROR while collecting results: {e}. Staged frames kept in {work_dir}", err=True)
        return EXIT_ERROR

    elapsed = (_dt.datetime.now() - started).total_seconds()
    if args.keep_frames:
        log(f"Staged and drawn frames kept in {work_dir} (--keep-frames)")
    else:
        shutil.rmtree(work_dir, ignore_errors=True)
        log("Staged frames deleted.")
    log(f"DONE in {elapsed:.0f} s. Results: {out_dir}")
    if ui and not args.pick_test:
        ui.info("Tracking finished", f"Results are in:\n{out_dir}")
    return EXIT_OK


def write_inputs_txt(out_dir, sel, use_paths, infos, mode, variant, use_event, fps, counts, n, warnings, work_dir, args,
                     expected):
    trimmed = len(set(expected.values())) > 1 or len(set(counts.values())) > 1
    lines = [
        f"mode: {mode}",
        f"variant: {variant}  ({paths.VARIANTS[variant]['ckpt']})",
        f"device: {args.device}  fp16: {args.fp16}",
        "",
        "inputs (original path -> stream):",
        f"  RGB   : {sel['rgb']} -> rgb_frame",
        f"  IR    : {sel['ir'] or 'none'} -> ir_frame" + ("" if sel["ir"] else " (hard links to the RGB frames)"),
        f"  EVENT : {sel['event'] or 'none'} -> event_frame"
        + ("" if sel["event"] else " (one blank white image of RGB size, hard-linked under every frame name)"),
    ]
    for k in ("rgb", "ir", "event"):
        if k in use_paths and Path(use_paths[k]) != Path(sel[k]):
            lines.append(f"  ({k.upper()} read from the ASCII copy {use_paths[k]})")
    lines += [
        "",
        f"event settings: --use_event_3 {'on' if use_event else 'off'}; --event_thresh 0.4 (authors' default)",
        f"fps: {fps:.6f} (all inputs extracted at the RGB rate)",
        "input properties:",
    ]
    for k, i in infos.items():
        lines.append(f"  {k}: {i['display_w']}x{i['display_h']}, {i['fps']:.3f} fps, {i['frames']} frames, "
                     f"{i['duration']:.3f} s")
    lines += [
        f"frames expected at the RGB rate: {expected}",
        f"frames extracted: {counts}",
        f"frames tracked: {n}" + (" (all inputs trimmed to the shortest)" if trimmed else " (no trimming)"),
        f"staging folder: {work_dir}",
        "",
        "warnings:" if warnings else "warnings: none",
    ] + [f"  - {w}" for w in warnings]
    (Path(out_dir) / "inputs.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        sys.exit(EXIT_ERROR)
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        print("ERROR: unexpected failure; see the message above and ..\\docs\\README_RUN.md", file=sys.stderr)
        sys.exit(EXIT_ERROR)
