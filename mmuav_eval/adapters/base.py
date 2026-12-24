"""What every tracker adapter offers."""
import os
import time
from dataclasses import dataclass


@dataclass
class RunResult:
    frames: int
    rows: int
    seconds: float


LINE = "{},{},{:.2f},{:.2f},{:.2f},{:.2f},{:.2f},-1,-1,-1\n"


class Adapter:
    slug = display_name = ""
    settings = {}

    def validate(self):
        """Return every problem found. An empty list means ready to run."""
        return []

    def describe(self):
        return {"slug": self.slug, "display_name": self.display_name, "settings": self.settings}

    def frames(self, seq, detections, camera):
        """Yield, for each frame, a list of (id, x, y, w, h, score)."""
        raise NotImplementedError

    def run_sequence(self, seq, detections, camera, out_file, on_frames=None):
        """Track one camera of one sequence and write one file with every frame."""
        start, n, lines = time.time(), 0, []
        if len(detections) != seq.length:
            raise RuntimeError(f"{seq.name}: {len(detections)} detection frames, {seq.length} images")
        for n, rows in enumerate(self.frames(seq, detections, camera), 1):
            lines += [LINE.format(n, *r) for r in rows]
            if on_frames and n % 50 == 0:
                on_frames(f"{seq.name}_{camera}", n)
        if n != seq.length:
            raise RuntimeError(f"{seq.name}: {n} frames processed, {seq.length} images")
        out_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_file.with_suffix(".tmp")
        tmp.write_text("".join(lines), encoding="ascii", newline="\n")
        os.replace(tmp, out_file)
        return RunResult(n, len(lines), round(time.time() - start, 1))


def track_rows(tracks):
    """The authors' output rule: every returned track with a positive area."""
    out = []
    for t in tracks:
        x, y, w, h = t.tlwh
        if w * h > 0:
            out.append((t.track_id, x, y, w, h, t.score))
    return out
