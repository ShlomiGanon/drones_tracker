"""Find the images of a sequence and read them ahead of time."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import cv2

from .common import DATA

FOLDERS = {"rgb": "rgb_frame", "ir": "ir_frame", "event": "event_frame"}


@dataclass
class SequenceInput:
    name: str
    folder: Path
    frames: dict            # camera -> image paths sorted by name; frame n is item n-1

    @property
    def length(self):
        return len(self.frames["rgb"])


def load_sequence(name, data=DATA):
    found = [p for p in Path(data).glob(f"**/test/{name}") if p.is_dir()]
    if len(found) != 1:
        raise RuntimeError(f"sequence {name}: expected one folder, found {len(found)}")
    frames = {c: sorted((found[0] / d).glob("*.jpg")) for c, d in FOLDERS.items()}
    names = {c: [p.name for p in v] for c, v in frames.items()}
    if not names["rgb"] or names["rgb"] != names["ir"] or names["rgb"] != names["event"]:
        raise RuntimeError(f"sequence {name}: the three cameras do not have the same frames "
                           + str({c: len(v) for c, v in names.items()}))
    return SequenceInput(name, found[0], frames)


def read_image(path):
    img = cv2.imread(str(path))
    if img is None:
        raise RuntimeError(f"cannot read {path}")
    return img


def images(*path_lists, ahead=32, threads=4):
    """Yield one tuple of images per frame, read in the background, in order."""
    todo = list(zip(*path_lists))
    with ThreadPoolExecutor(threads) as pool:
        waiting, nxt = [], 0
        while waiting or nxt < len(todo):
            while nxt < len(todo) and len(waiting) < ahead:
                waiting.append([pool.submit(read_image, p) for p in todo[nxt]])
                nxt += 1
            yield tuple(f.result() for f in waiting.pop(0))
