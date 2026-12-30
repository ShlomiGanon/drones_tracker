"""Access to the authors' code and settings, through the repository's own adapter."""
import hashlib
import importlib.util
import os
import sys

import torch

from .common import REPO

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from mmuav_adapter import paths, runtime, shims  # noqa: E402


def prepare():
    """Shims, single-threaded CPU work per process, and the weights folder as current folder."""
    shims.install()
    torch.set_num_threads(1)
    import cv2
    cv2.setNumThreads(1)
    os.chdir(paths.weights_dir())


def settings(use_event=True, device="gpu"):
    """The authors' parsed arguments for the DefConv variant (script/final_def.sh)."""
    mod = runtime.load_authors_module()
    argv = runtime.build_authors_argv("unused", "defconv", use_event, device, False, save_frames=False)
    args = runtime.check_flags_with_authors_parser(mod, argv)
    args.name, args.ablation, args.fps, args.batch_size, args.trt = "seq", False, 30, 1, False
    args.device = torch.device("cuda" if device == "gpu" else "cpu")
    return mod, args


def use_real_gmc():
    """BoT-SORT needs the authors' own GMC class, which the shims replace with a stub."""
    spec = importlib.util.spec_from_file_location("tracker.gmc", str(REPO / "tracker" / "gmc.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules["tracker.gmc"] = module
    spec.loader.exec_module(module)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def weight_hashes(names):
    return {n: sha256(paths.weights_dir() / n) for n in names}
