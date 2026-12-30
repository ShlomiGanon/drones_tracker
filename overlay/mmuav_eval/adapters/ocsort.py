"""OC-SORT (MIT, see third_party/ocsort/LICENSE) on the saved boxes. Motion only, no images."""
import numpy as np

from .base import Adapter


class OcSortAdapter(Adapter):
    def __init__(self, entry):
        self.slug, self.display_name = entry["slug"], entry["display_name"]
        self.settings, self.source = dict(entry["settings"]), entry["source"]

    def describe(self):
        return {**super().describe(), "source": self.source, "weights": {}}

    def frames(self, seq, detections, camera):
        from ..third_party.ocsort.ocsort import OCSort

        tracker = OCSort(**self.settings)
        size = (1, 1)                       # same size twice, so OC-SORT rescales nothing
        for det in detections:
            boxes = np.concatenate([det[:, :4], det[:, 4:5] * det[:, 5:6]], axis=1).astype(np.float64)
            out = tracker.update(boxes, size, size)      # also called with an empty list
            # OC-SORT returns no score; the evaluator does not use it.
            yield [(int(i), x1, y1, x2 - x1, y2 - y1, 1.0) for x1, y1, x2, y2, i in out
                   if x2 > x1 and y2 > y1]
