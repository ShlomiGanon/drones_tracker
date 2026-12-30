"""Folders, sequence lists and small helpers shared by all steps."""
import json
import os
import time
from pathlib import Path

PKG = Path(__file__).resolve().parent
ROOT = PKG.parent
REPO = ROOT / "repo"


def work_folder():
    """MMUAV_WORK if it is set, the folder around the project if it holds the toolkit, otherwise data/experiments."""
    if os.environ.get("MMUAV_WORK"):
        return Path(os.environ["MMUAV_WORK"]).resolve()
    return ROOT.parent if (ROOT.parent / "toolkit").is_dir() else ROOT / "data" / "experiments"


WORK = work_folder()
DATA = WORK / "data"
OUTPUTS = ROOT / "data" / "output" if ROOT in WORK.parents else WORK / "outputs"
CAMERAS = ("rgb", "ir")
LABEL_STEP = 20                 # labels exist on frames 1, 21, 41, ...


def toolkit_dir():
    """The authors' evaluation toolkit: WORK/toolkit, or the one that START.bat downloads to repo/evaluation."""
    found = sorted((WORK / "toolkit").glob("MM-UAV-Evaluation-ToolKit-*"))
    if not found and (REPO / "evaluation" / "data" / "gt").is_dir():
        return REPO / "evaluation"
    if len(found) != 1:
        raise SystemExit(f"STOP: expected one evaluation toolkit, found {len(found)} in {WORK / 'toolkit'} and none in {REPO / 'evaluation'}.\n"
                         "Click 'Install Dependencies' in the window of START.bat to add it.")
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
