"""Folders, sequence lists and small helpers shared by all steps."""
import json
import os
import time
from pathlib import Path

PKG = Path(__file__).resolve().parent
ROOT = PKG.parent
REPO = ROOT / "repo"
WORK = Path(os.environ.get("MMUAV_WORK", ROOT.parent))
DATA = WORK / "data"
OUTPUTS = WORK / "outputs"
CAMERAS = ("rgb", "ir")
LABEL_STEP = 20                 # labels exist on frames 1, 21, 41, ...


def toolkit_dir():
    found = sorted((WORK / "toolkit").glob("MM-UAV-Evaluation-ToolKit-*"))
    if len(found) != 1:
        raise SystemExit(f"STOP: expected one evaluation toolkit in {WORK / 'toolkit'}, found {len(found)}")
    return found[0]


def sequence_list(name="eval_seqs.txt"):
    return (PKG / "configs" / name).read_text().split()


def fixed_list(n=40):
    """The first n sequences of the fixed shuffle: 40 are the main list, 121 the full test set."""
    names = sequence_list() + sequence_list("rest_seqs.txt")
    if not 1 <= n <= len(names):
        raise SystemExit(f"STOP: the fixed list has {len(names)} sequences, not {n}")
    return names[:n]


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(value, indent=1), encoding="utf-8")
    for attempt in range(10):   # Windows refuses the swap while someone reads the file
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.1)
    os.replace(tmp, path)
