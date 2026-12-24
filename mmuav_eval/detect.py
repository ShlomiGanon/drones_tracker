"""Detection pass: the authors' two-camera detector, once per sequence.

The per-frame steps follow image_track() in the authors' tools/masort-multi2-event.py
(MMA-SORT, see repo/LICENSE and NOTICE.md). Changed: the boxes of every frame are saved
instead of being passed to a tracker, and no images are drawn or written.
"""
import os
import time

import numpy as np

from .common import CAMERAS
from .sequences import images, load_sequence


class Detector:
    def __init__(self):
        import torch
        from . import authors

        authors.prepare()
        self.mod, args = authors.settings()
        exp = self.mod.get_exp(args.exp_file, args.name)
        exp.test_conf = args.conf
        model = exp.get_model().to(args.device)
        model.eval()
        ckpt = torch.load(args.ckpt, map_location="cpu")
        model.load_state_dict(ckpt["model"])
        if args.fuse:
            model = self.mod.fuse_model(model)
        self.exp = exp
        self.predictor = self.mod.Predictor(model, exp, args.device, args.fp16)
        self.timer = self.mod.Timer()

    def boxes(self, out, info):
        """All 7 columns in original pixels, or an empty array."""
        if out[0] is None:
            return np.zeros((0, 7), np.float32)
        size = self.exp.test_size
        scale = min(size[0] / float(info["height"]), size[1] / float(info["width"]))
        det = out[0].cpu().numpy()[:, :7]
        det[:, :4] /= scale
        return det

    def run(self, name, out_dir, on_frames=None):
        seq = load_sequence(name)
        start, found, n = time.time(), {c: [] for c in CAMERAS}, 0
        for rgb, ir in images(seq.frames["rgb"], seq.frames["ir"]):
            o_rgb, o_ir, i_rgb, i_ir = self.predictor.inference(rgb, ir, self.timer)
            found["rgb"].append(self.boxes(o_rgb, i_rgb))
            found["ir"].append(self.boxes(o_ir, i_ir))
            n += 1
            if on_frames and n % 50 == 0:
                on_frames(name, n)
        if n != seq.length:
            raise RuntimeError(f"{name}: {n} frames processed, {seq.length} images")
        for c in CAMERAS:
            path = detection_file(out_dir, name, c)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp.npz")
            np.savez(tmp, boxes=np.concatenate(found[c]).astype(np.float32),
                     counts=np.array([len(d) for d in found[c]], np.int32), frames=n)
            os.replace(tmp, path)
        return {"frames": n, "seconds": round(time.time() - start, 1)}


def detection_file(out_dir, name, camera):
    return out_dir / "detections" / f"{name}_{camera}.npz"


def load_detections(path):
    """A list with one (n, 7) array per frame."""
    with np.load(path) as z:
        boxes, counts, frames = z["boxes"], z["counts"], int(z["frames"])
    if len(counts) != frames or counts.sum() != len(boxes) or boxes.dtype != np.float32:
        raise RuntimeError(f"damaged detection file {path}")
    return np.split(boxes, np.cumsum(counts)[:-1])
