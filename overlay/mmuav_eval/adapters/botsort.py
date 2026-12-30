"""BoT-SORT with its appearance model: the tracker files that ship with the authors' code."""
import copy

from ..sequences import images
from .base import Adapter, track_rows


class BotSortAdapter(Adapter):
    def __init__(self, entry):
        from .. import authors

        authors.prepare()
        self.slug, self.display_name = entry["slug"], entry["display_name"]
        self.settings, self.source, self.weights = dict(entry["settings"]), entry["source"], entry["weights"]
        self.crops = entry.get("crops", "as_shipped")
        _, args = authors.settings(use_event=False)
        self.args = copy.copy(args)
        for k, v in self.settings.items():
            if not hasattr(self.args, k):
                raise RuntimeError(f"BoT-SORT has no setting {k}")
            setattr(self.args, k, v)
        authors.use_real_gmc()
        from tracker import bot_sort, bot_sort2

        if self.crops == "box":
            # The shipped get_crops() reads (x1, y1, x2, y2) boxes as (centre x, centre y, w, h)
            # and cuts out the wrong region. Here each crop is taken from the box itself,
            # with the shipped crop_targets() and its margins.
            for m in (bot_sort, bot_sort2):
                m.get_crops = lambda img_rgb, dets, m=m: [m.crop_targets(b[:4], img_rgb) for b in dets]
        elif self.crops != "as_shipped":
            raise RuntimeError(f"unknown crops setting {self.crops}")
        self.classes = {"rgb": bot_sort.BoTSORT, "ir": bot_sort2.BoTSORT2}

    def describe(self):
        from .. import authors

        return {**super().describe(), "source": self.source, "crops": self.crops,
                "weights": authors.weight_hashes(self.weights)}

    def frames(self, seq, detections, camera):
        tracker = self.classes[camera](self.args, frame_rate=self.args.fps)
        for det, (img,) in zip(detections, images(seq.frames[camera])):
            yield track_rows(tracker.update(det.copy(), img)) if len(det) else []
