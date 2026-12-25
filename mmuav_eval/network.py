"""The authors' two-camera detector with switches for OGAA and ADFM.

SwitchFusion.forward is a copy of Fusion.forward in repo/yolox/models/yolo_pafpn2_def.py
(MMA-SORT, see repo/LICENSE and NOTICE.md) with two switches. Nothing is trained and the
weights are the same; the parts are switched off at inference.

OGAA off: every alignment offset is zero, so nothing is moved.
ADFM off: the learned fusion weights are not used; plain addition, as in the authors'
          yolo_pafpn2_def_noFusion.py.
"""
import os

import numpy as np
import torch
import torchvision

from .common import CAMERAS
from .detect import Detector, detection_file

VERSIONS = {"full": (True, True), "OGAA_OFF": (False, True), "ADFM_OFF": (True, False)}    # OGAA on, ADFM on


def no_offset(align, x):
    """Align_DefConv.forward with every offset set to zero."""
    weight = align.weight.to(device=x.device, dtype=x.dtype)
    offset = x.new_zeros(x.shape[0], 2 * weight.shape[2] * weight.shape[3], *x.shape[2:])
    return torchvision.ops.deform_conv2d(input=x, offset=offset, weight=weight)


class SwitchFusion(torch.nn.Module):
    def __init__(self, authors_fusion):
        super().__init__()
        self.f, self.ogaa, self.adfm = authors_fusion, True, True

    def forward(self, x_rgb, x_ir):
        f = self.f
        if self.ogaa:
            both = torch.cat([f.conv1(x_rgb), f.conv1(x_ir)], dim=1)
            x_rgb_offset, x_ir_offset = f.align_for_rgb(x_rgb, both), f.align_for_ir(x_ir, both)
        else:
            x_rgb_offset, x_ir_offset = no_offset(f.align_for_rgb, x_rgb), no_offset(f.align_for_ir, x_ir)
        if self.adfm:
            return f.AdaptiveFusion_for_rgb(x_rgb, x_ir_offset) + x_rgb, f.AdaptiveFusion_for_ir(x_ir, x_rgb_offset) + x_ir
        return x_ir_offset + x_rgb, x_rgb_offset + x_ir


class Once(torch.nn.Module):
    """Runs a backbone once per image; the next versions of the same image reuse its result."""
    def __init__(self, backbone):
        super().__init__()
        self.backbone, self.result = backbone, None

    def forward(self, x):
        if self.result is None:
            self.result = self.backbone(x)
        return self.result


class SwitchDetector(Detector):
    def __init__(self):
        super().__init__()
        net = self.predictor.model.backbone
        net.backbone_rgb, net.backbone_ir = Once(net.backbone_rgb), Once(net.backbone_ir)
        net.Fusion0, net.Fusion1, net.Fusion2 = (SwitchFusion(x) for x in (net.Fusion0, net.Fusion1, net.Fusion2))
        self.net = net

    def switch(self, version):
        for f in (self.net.Fusion0, self.net.Fusion1, self.net.Fusion2):
            f.ogaa, f.adfm = VERSIONS[version]

    def new_image(self):
        self.net.backbone_rgb.result = self.net.backbone_ir.result = None

    def frame(self, rgb, ir, versions, share=True):
        """{version: (colour boxes, thermal boxes)}. The steps are those of the authors' Predictor.inference."""
        p, out = self.predictor, {}
        x, y = (torch.from_numpy(self.mod.preproc(i, p.test_size)[0]).unsqueeze(0).float().to(p.device) for i in (rgb, ir))
        if p.fp16:
            x, y = x.half(), y.half()
        info = [{"height": i.shape[0], "width": i.shape[1]} for i in (rgb, ir)]
        self.new_image()
        with torch.no_grad():
            for v in versions:
                if not share:
                    self.new_image()
                self.switch(v)
                res = [self.mod.postprocess(o, p.num_classes, p.confthre, p.nmsthre) for o in p.model(x, y)]
                out[v] = tuple(self.boxes(o, i) for o, i in zip(res, info))
        return out


def save(out_dir, name, found):
    """found: one (colour boxes, thermal boxes) per frame. The format is that of detect.py."""
    for k, c in enumerate(CAMERAS):
        path = detection_file(out_dir, name, c)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp.npz")
        np.savez(tmp, boxes=np.concatenate([f[k] for f in found]).astype(np.float32), counts=np.array([len(f[k]) for f in found], np.int32), frames=len(found))
        os.replace(tmp, path)
