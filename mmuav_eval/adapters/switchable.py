"""MMA-SORT with some systems switched off: the switchable copy in mmuav_eval/mmasort."""
from ..sequences import images
from .base import track_rows
from .mmasort import MmaSortAdapter


class SwitchableAdapter(MmaSortAdapter):
    def __init__(self, entry):
        super().__init__()
        from ..mmasort.tracker import make_tracker

        self.slug, self.display_name, self.on, self.make = entry["slug"], entry["display_name"], tuple(entry["on"]), make_tracker

    def describe(self):
        return {**super().describe(), "source": "mmuav_eval/mmasort/tracker.py, a switchable copy of repo/tracker/ma_sort_event.py and ma_sort2_event.py"}

    def frames(self, seq, detections, camera):
        tracker = self.make(camera, self.args, self.on, frame_rate=self.args.fps)
        for det, (img, event) in zip(detections, images(seq.frames[camera], seq.frames["event"])):
            # as in the original: the tracker is not called on a frame without detections
            yield track_rows(tracker.update(det.copy(), img, event)) if len(det) else []
