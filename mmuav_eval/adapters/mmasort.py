"""MMA-SORT with colour, thermal and Event input: the authors' own tracker classes."""
from ..sequences import images
from .base import Adapter, track_rows

WEIGHTS = ("YOLOX_outputs/yolox_s_2_def-tuning-fusion-head/best_ckpt.pth.tar",
           "pretrained/multi_uav-rgb.t7", "pretrained/multi_uav-ir.t7")


class MmaSortAdapter(Adapter):
    slug, display_name = "mmasort", "MMA-SORT"

    def __init__(self, entry=None):
        from .. import authors

        authors.prepare()
        _, self.args = authors.settings()
        from tracker.ma_sort2_event import MASORT2
        from tracker.ma_sort_event import MASORT

        self.classes = {"rgb": MASORT, "ir": MASORT2}
        self.settings = {k: str(v) for k, v in vars(self.args).items()}

    def describe(self):
        from .. import authors

        return {**super().describe(), "source": "repo/tracker/ma_sort_event.py, repo/tracker/ma_sort2_event.py",
                "weights": authors.weight_hashes(WEIGHTS)}

    def frames(self, seq, detections, camera):
        tracker = self.classes[camera](self.args, frame_rate=self.args.fps)
        for det, (img, event) in zip(detections, images(seq.frames[camera], seq.frames["event"])):
            # The original does not call the tracker on a frame without detections.
            yield track_rows(tracker.update(det.copy(), img, event)) if len(det) else []
