"""Bridge between our launcher and the authors' tools/masort-multi2-event.py.

The authors' loop (process_sequences -> main -> image_track) runs unchanged.
What this module does around it:
  * stages frames in the dataset layout the authors expect
    (<work>\\w<id>\\test\\seq01\\{rgb_frame,ir_frame,event_frame}\\%06d.jpg)
  * fills missing modalities with data, not code:
      - no IR    -> ir_frame\\ holds hard links to the RGB frames
      - no event -> event_frame\\ holds one white image (RGB size) hard-linked under
                   every frame name (EventExtractor treats white as background);
                   --use_event_3 stays off
  * builds the argv the authors' own parser accepts (as in script\\final_*.sh)
  * sets the current folder to the weights folder (cwd-relative weight paths)
  * points exp.output_dir at the staging folder
"""
import importlib.util
import os
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

from . import paths

SEQ_NAME = "seq01"
FRAME_PATTERN = "%06d.jpg"
STREAMS = ("rgb_frame", "ir_frame", "event_frame")

# Fixed tracker settings, copied from the authors' script\final_def.sh / final_stn.sh.
AUTHORS_FIXED_FLAGS = [
    "--benchmark", "MMMUAV",
    "--eval", "test",
    "--track_high_thresh", "0.1",
    "--track_low_thresh", "0.1",
    "--new_track_thresh", "0.7",
    "--conf", "0.3",
    "--appearance_thresh", "0.20",
    "--proximity_thresh", "0.9",
    "--use_recent", "True",
    "--with-reid",
    "--fuse",
    "--use_iou_3",
    "--use_app_3",
]


# ------------------------------------------------------------------ staging
def new_work_dir(work_root=None) -> Path:
    """Create data\\work\\w<id> with the next free number."""
    root = Path(work_root or paths.WORK_DIR)
    root.mkdir(parents=True, exist_ok=True)
    n = 1
    while (root / f"w{n}").exists():
        n += 1
    d = root / f"w{n}"
    d.mkdir()
    return d


def seq_dir(work_dir) -> Path:
    return Path(work_dir) / "test" / SEQ_NAME


def stream_dirs(work_dir, create=True):
    s = seq_dir(work_dir)
    dirs = {name: s / name for name in STREAMS}
    if create:
        for d in dirs.values():
            d.mkdir(parents=True, exist_ok=True)
    return dirs


def link_or_copy(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def link_folder(src_dir, dst_dir, names):
    for n in names:
        link_or_copy(Path(src_dir) / n, Path(dst_dir) / n)


def make_blank_event(event_dir, names, width, height):
    """One white image of RGB size, hard-linked under every frame name."""
    import cv2
    import numpy as np

    event_dir = Path(event_dir)
    first = event_dir / names[0]
    blank = np.full((height, width, 3), 255, dtype=np.uint8)
    if not cv2.imwrite(str(first), blank):
        raise RuntimeError(f"could not write blank event frame {first}")
    for n in names[1:]:
        link_or_copy(first, event_dir / n)


def list_frames(d):
    return sorted(p.name for p in Path(d).iterdir() if p.is_file())


def check_rgb_once(work_dir):
    """The authors build IR/event paths with img_path.replace('rgb', ...) over the
    WHOLE path, so 'rgb' must occur exactly once (in 'rgb_frame')."""
    sample = str(stream_dirs(work_dir, create=False)["rgb_frame"] / "000001.jpg")
    count = sample.count("rgb")
    if count != 1:
        raise RuntimeError(
            f"'rgb' occurs {count} times in the staging path {sample}. The authors' code replaces "
            "every 'rgb' in the path; move the package to a folder whose path has no 'rgb' in it."
        )
    if not paths.is_ascii(sample):
        raise RuntimeError(f"staging path is not ASCII-only (cv2.imread fails): {sample}")


def validate_stage(work_dir):
    """All three folders exist, are non-empty and hold identical file lists."""
    dirs = stream_dirs(work_dir, create=False)
    lists = {}
    for name, d in dirs.items():
        if not d.is_dir():
            raise RuntimeError(f"missing staging folder {d}")
        lists[name] = list_frames(d)
    if not lists["rgb_frame"]:
        raise RuntimeError("no RGB frames staged")
    for name in ("ir_frame", "event_frame"):
        if lists[name] != lists["rgb_frame"]:
            raise RuntimeError(
                f"{name} file list differs from rgb_frame ({len(lists[name])} vs {len(lists['rgb_frame'])} files)"
            )
    check_rgb_once(work_dir)
    return len(lists["rgb_frame"])


# ------------------------------------------------------------------ authors' code
def load_authors_module():
    """Import tools/masort-multi2-event.py as a module (file name has a dash)."""
    name = "masort_multi2_event"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, str(paths.AUTHORS_TRACKER))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def resolve_device(device):
    """'auto' | 'gpu' | 'cpu' -> the authors' value ('gpu' or 'cpu')."""
    if device in (None, "auto"):
        import torch

        return "gpu" if torch.cuda.is_available() else "cpu"
    if device in ("gpu", "cuda"):
        return "gpu"
    return "cpu"


def build_authors_argv(data_path, variant, use_event, device, fp16, save_frames=True, ckpt=None):
    """argv for the authors' make_parser(); only flags it defines."""
    v = paths.VARIANTS[variant]
    argv = [
        str(paths.AUTHORS_TRACKER),
        str(data_path),
        "--experiment-name", v["experiment_name"],
        "--p", "1",
        "--exp_file", str(v["exp_file"]),
        "--ckpt", ckpt or v["ckpt"],
        "--device", device,
    ] + AUTHORS_FIXED_FLAGS
    if use_event:
        argv.append("--use_event_3")  # --event_thresh stays at the authors' default 0.4
    if save_frames:
        argv.append("--save-frames")
    if fp16:
        argv.append("--fp16")
    return argv


def check_flags_with_authors_parser(mod, argv):
    """Parse argv with the authors' own parser; fail on any unknown flag."""
    parser = mod.make_parser()
    args, unknown = parser.parse_known_args(argv[1:])
    if unknown:
        raise RuntimeError(f"authors' parser does not accept: {unknown}")
    return args


@contextmanager
def _cwd(path):
    old = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


@contextmanager
def _argv(argv):
    old = sys.argv
    sys.argv = list(argv)
    try:
        yield
    finally:
        sys.argv = old


def result_paths(output_root, variant):
    exp_dir = Path(output_root) / paths.VARIANTS[variant]["experiment_name"]
    return {
        "rgb_txt": exp_dir / "track_results_rgb" / f"{SEQ_NAME}.txt",
        "ir_txt": exp_dir / "track_results_ir" / f"{SEQ_NAME}.txt",
        "rgb_frames": exp_dir / "track_results_rgb" / SEQ_NAME,
        "ir_frames": exp_dir / "track_results_ir" / SEQ_NAME,
    }


def run_authors_tracker(work_dir, variant="defconv", use_event=False, device="auto", fp16=False,
                        weights_dir=None, output_root=None, mock_detector=False, log=print):
    """Run the authors' process_sequences() on the staged sequence."""
    from . import shims

    shims.install()
    work_dir = Path(work_dir).resolve()
    output_root = Path(output_root or (work_dir / "authors_output")).resolve()
    wdir = paths.weights_dir(weights_dir)
    missing = [w for w in paths.REQUIRED_WEIGHTS if not (wdir / w).is_file()]
    if missing:
        raise RuntimeError(f"missing weight files in {wdir}: {missing}")

    n = validate_stage(work_dir)
    dev = resolve_device(device)
    if fp16 and dev != "gpu":
        raise RuntimeError("--fp16 needs a CUDA GPU")

    mod = load_authors_module()

    ckpt = None
    patch_exp = None
    if mock_detector:
        from . import mock_detector as md

        ckpt, patch_exp = md.prepare(work_dir)

    argv = build_authors_argv(work_dir, variant, use_event, dev, fp16, ckpt=ckpt)
    check_flags_with_authors_parser(mod, argv)
    log("authors' argv: " + " ".join(argv[1:]))
    log(f"frames: {n}   weights: {wdir}   staging output: {output_root}")

    original_get_exp = mod.get_exp

    def get_exp(exp_file, exp_name):
        exp = original_get_exp(exp_file, exp_name)
        exp.output_dir = str(output_root)
        if patch_exp:
            patch_exp(exp)
        return exp

    mod.get_exp = get_exp
    try:
        with _cwd(wdir), _argv(argv):
            # Same call the authors' __main__ makes for one chunk of sequences.
            mod.process_sequences([SEQ_NAME], str(work_dir), fp16, dev, False)
    finally:
        mod.get_exp = original_get_exp
    if shims.SUPPRESSED_LINES:
        log(f"(silenced {shims.SUPPRESSED_LINES} build-time layer-listing lines from exp.get_model())")
    return result_paths(output_root, variant)
