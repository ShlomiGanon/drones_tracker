"""Mocked detector for tests on weak PCs (no real detection).

Replaces only the detector network returned by exp.get_model(). Everything else
is the authors' code: image reading, preproc, postprocess/NMS, both MA-SORT
trackers, the ReID extractors (real ReID weights), drawing and result writing.

The mock returns raw YOLOX-style outputs (1, A, 5 + num_classes) in the network
input scale with two boxes that move a few pixels per frame.
"""
from pathlib import Path

import torch
import torch.nn as nn


class MockDetector(nn.Module):
    def __init__(self, test_size=(640, 640), num_classes=1):
        super().__init__()
        self.dummy = nn.Parameter(torch.zeros(1))
        self.test_size = tuple(test_size)
        self.num_classes = num_classes
        self.calls = 0

    def _out(self, x, t):
        h, w = self.test_size
        a = (h // 8) * (w // 8) + (h // 16) * (w // 16) + (h // 32) * (w // 32)
        out = torch.zeros((x.shape[0], a, 5 + self.num_classes), dtype=x.dtype, device=x.device)
        # two drones in the top-left part (always inside the letterboxed image)
        boxes = [
            (60 + 3 * (t % 60), 80 + 1 * (t % 60), 40, 28),
            (220 - 2 * (t % 60), 140 + 2 * (t % 60), 36, 24),
        ]
        for i, (cx, cy, bw, bh) in enumerate(boxes):
            out[:, i, 0:4] = torch.tensor([cx, cy, bw, bh], dtype=x.dtype)
            out[:, i, 4] = 0.95
            out[:, i, 5] = 0.95
        return out

    def forward(self, x1, x2=None, *a, **k):
        t = self.calls
        self.calls += 1
        out = self._out(x1, t)
        return out, out.clone()


def prepare(work_dir):
    """Write a tiny checkpoint for the mock and return (ckpt_path, exp_patcher)."""
    ckpt = Path(work_dir) / "mock_ckpt.pth"
    torch.save({"model": MockDetector().state_dict()}, ckpt)

    def patch(exp):
        exp.get_model = lambda: MockDetector(exp.test_size, exp.num_classes)

    return str(ckpt), patch
