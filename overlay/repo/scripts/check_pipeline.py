"""The authors' original loop in all four modes, with a mocked detector.

    python scripts\\check_pipeline.py [--frames 45] [--keep]

For each mode (rgb, rgb-ir, rgb-ev, rgb-ir-ev):
  * stage synthetic frames exactly like run_video.py (hard-linked IR copy /
    blank event image when a modality is missing)
  * check the frame paths the authors derive with path.replace('rgb', 'ir'/'event')
  * check the authors' own parser accepts the flags
  * run python -m mmuav_adapter.tracker_run --mock-detector (authors' process_sequences ->
    main -> image_track with real ReID, real drawing, real result writing)
  * check: --use_event_3 only with real event input, result files (frames 1, 21, 41, ...),
    drawn RGB and IR frames (one per input frame, identical names)
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))
from mmuav_adapter import shims  # noqa: E402

shims.install(filter_build_prints=False)
from mmuav_adapter import paths, runtime  # noqa: E402

MODES = ["rgb", "rgb-ir", "rgb-ev", "rgb-ir-ev"]


def write_frames(d, kind, n, w, h):
    import cv2
    from make_test_video import frame

    d.mkdir(parents=True, exist_ok=True)
    for t in range(n):
        cv2.imwrite(str(d / f"{t + 1:06d}.jpg"), frame(kind, w, h, t, 30.0))


def stage(work, mode, n):
    dirs = runtime.stream_dirs(work)
    write_frames(dirs["rgb_frame"], "rgb", n, 640, 360)
    names = runtime.list_frames(dirs["rgb_frame"])
    if "-ir" in mode:
        write_frames(dirs["ir_frame"], "ir", n, 320, 256)
    else:
        runtime.link_folder(dirs["rgb_frame"], dirs["ir_frame"], names)
    if mode.endswith("-ev"):
        write_frames(dirs["event_frame"], "event", n, 346, 260)
    else:
        runtime.make_blank_event(dirs["event_frame"], names, 640, 360)
    return dirs, names


def check_mode(mode, n, mod, keep, problems):
    def bad(msg):
        problems.append(f"[{mode}] {msg}")
        print(f"  FAIL {msg}")

    print(f"\n=== mode {mode} ===")
    work = runtime.new_work_dir()
    try:
        dirs, names = stage(work, mode, n)
        runtime.validate_stage(work)
        print(f"  staged {len(names)} frames; identical file lists")
        # paths exactly as the authors derive them (image_track, lines 214-215)
        files = mod.get_image_list(str(dirs["rgb_frame"]))
        files.sort()
        for f in files:
            for target in (f.replace("rgb", "ir"), f.replace("rgb", "event")):
                if not Path(target).is_file():
                    bad(f"derived path missing: {target}")
                    break
        print(f"  authors' derived IR/event paths exist for all {len(files)} frames")
        if mode == "rgb":
            same = all(Path(dirs["ir_frame"] / x).samefile(dirs["rgb_frame"] / x) for x in names)
            print(f"  IR frames are hard links to RGB: {same}")
        if not mode.endswith("-ev"):
            ev = {(dirs['event_frame'] / x).stat().st_ino for x in names}
            print(f"  event folder: one blank image under {len(names)} names (distinct files: {len(ev)})")
            if len(ev) != 1:
                bad("blank event frames are not one hard-linked file")

        use_event = mode.endswith("-ev")
        argv = runtime.build_authors_argv(work, "defconv", use_event, "cpu", False)
        args = runtime.check_flags_with_authors_parser(mod, argv)
        print(f"  authors' parser accepts the flags (use_event_3={args.use_event_3}, p={args.p}, "
              f"save_frames={args.save_frames}, with_reid={args.with_reid})")
        if args.use_event_3 != use_event:
            bad("use_event_3 does not match the mode")

        out = work / "authors_output"
        cmd = [sys.executable, "-X", "utf8", "-m", "mmuav_adapter.tracker_run", "--data-path", str(work),
               "--variant", "defconv", "--device", "cpu", "--output-root", str(out), "--mock-detector"]
        if use_event:
            cmd.append("--use-event")
        r = subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, encoding="utf-8", errors="replace")
        log = r.stdout + r.stderr
        if r.returncode != 0:
            print(log[-3000:])
            bad(f"tracker_run exit code {r.returncode}")
            return
        m = re.search(r"authors' argv: (.*)", log)
        flags = m.group(1) if m else ""
        if ("--use_event_3" in flags) != use_event:
            bad("--use_event_3 flag wrong in the authors' argv")
        for f in ("--p 1", "--save-frames", "--with-reid", "--fuse", "--use_iou_3", "--use_app_3"):
            if f not in flags:
                bad(f"flag {f} missing")
        if "image_track" not in log:
            bad("the authors' image_track did not log")
        res = runtime.result_paths(out, "defconv")
        for k in ("rgb_txt", "ir_txt"):
            p = res[k]
            if not p.is_file():
                bad(f"missing result file {p.name} ({k})")
                continue
            rows = [l for l in p.read_text().splitlines() if l.strip()]
            frames = sorted({int(l.split(",")[0]) for l in rows})
            allowed = set(range(1, n + 1, 20))
            print(f"  {k}: {len(rows)} rows, frames {frames}")
            if not rows:
                bad(f"{k} is empty")
            if not set(frames) <= allowed:
                bad(f"{k} has frames outside 1, 21, 41, ...")
        for k in ("rgb_frames", "ir_frames"):
            got = sorted(x.name for x in res[k].glob("*.jpg")) if res[k].is_dir() else []
            print(f"  {k}: {len(got)} drawn frames")
            if got != names:
                bad(f"{k}: drawn frame names differ from the input frames")
        print("  OK" if not [p for p in problems if p.startswith(f"[{mode}]")] else "  problems above")
    finally:
        if keep:
            print(f"  kept {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


def main():
    p = argparse.ArgumentParser(description="Authors' loop in all four modes with a mocked detector.")
    p.add_argument("--frames", type=int, default=45)
    p.add_argument("--keep", action="store_true", help="keep the staging folders")
    p.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    a = p.parse_args()
    work_root_existed = paths.WORK_DIR.exists()
    mod = runtime.load_authors_module()
    problems = []
    for mode in a.modes:
        try:
            check_mode(mode, a.frames, mod, a.keep, problems)
        except Exception as e:
            import traceback

            traceback.print_exc()
            problems.append(f"[{mode}] {e}")
    if not a.keep and not work_root_existed and paths.WORK_DIR.exists() and not any(paths.WORK_DIR.iterdir()):
        paths.WORK_DIR.rmdir()
    print()
    for pr in problems:
        print("PROBLEM", pr)
    print("CHECK_PIPELINE", "PASS" if not problems else "FAIL")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
