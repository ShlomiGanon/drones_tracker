"""Default locations of the portable package.

Layout:
    <root>\\repo\\            the authors' repo + our adapter, scripts, weights
    <root>\\data\\input\\     user videos (just a place to keep them)
    <root>\\data\\output\\    one folder per run
    <root>\\data\\work\\      temporary staging of frames
    <root>\\docs\\
<root> is the parent folder of repo\\, wherever the package was copied.
"""
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = REPO.parent

DATA = ROOT / "data"
INPUT_DIR = DATA / "input"
OUTPUT_DIR = DATA / "output"
WORK_DIR = DATA / "work"
DOCS = ROOT / "docs"

SCRIPTS = REPO / "scripts"
TOOLS = REPO / "tools"
AUTHORS_TRACKER = TOOLS / "masort-multi2-event.py"
EXP_DIR = REPO / "yolox" / "exps" / "example" / "custom"
DEPENDENCIES = REPO.parent / "setup" / "dependencies.json"


def model_files():
    """The model files of setup\\dependencies.json: (sha256, size, path below the weights folder)."""
    deps = json.loads(DEPENDENCIES.read_text(encoding="utf-8"))["dependencies"]
    return [(f["sha256"], f["size"], f["to"].split("weights/", 1)[1]) for d in deps if d["id"] == "weights" for f in d["files"]]


def weights_dir(override=None) -> Path:
    """Weights folder: explicit override > MMUAV_WEIGHTS_DIR > <repo>\\weights."""
    if override:
        return Path(override).resolve()
    env = os.environ.get("MMUAV_WEIGHTS_DIR")
    if env:
        return Path(env).resolve()
    return REPO / "weights"


# Variant -> files, exactly as in the authors' script\final_def.sh / final_stn.sh.
# Checkpoint paths are relative to the weights folder, which becomes the current
# folder during a run (the authors load weights by cwd-relative paths).
VARIANTS = {
    "defconv": {
        "exp_file": EXP_DIR / "yolox_s_2_def-tuning-fusion-head.py",
        "ckpt": "YOLOX_outputs/yolox_s_2_def-tuning-fusion-head/best_ckpt.pth.tar",
        "experiment_name": "MMA-SORT-Def",
    },
    "stn": {
        "exp_file": EXP_DIR / "yolox_s_2_stn-tuning-fusion-head.py",
        "ckpt": "YOLOX_outputs/yolox_s_2_stn-tuning-fusion-head/best_ckpt.pth.tar",
        "experiment_name": "MMA-SORT-STN",
    },
}
STAGE1_CKPT = "YOLOX_outputs/yolox_s_2_stream/best_ckpt.pth.tar"
STAGE1_EXP_FILE = EXP_DIR / "yolox_s_2_pretrain.py"
REID_CKPTS = {"rgb": "pretrained/multi_uav-rgb.t7", "ir": "pretrained/multi_uav-ir.t7"}
# num_classes the authors pass to Extractor (tracker/ma_sort_event.py:280, ma_sort2_event.py:277)
REID_NUM_CLASSES = {"rgb": 2915, "ir": 2913}

# Every weight file a run needs (relative to the weights folder).
REQUIRED_WEIGHTS = [
    REID_CKPTS["rgb"],
    REID_CKPTS["ir"],
    VARIANTS["defconv"]["ckpt"],
    VARIANTS["stn"]["ckpt"],
    STAGE1_CKPT,
]


def is_ascii(p) -> bool:
    try:
        str(p).encode("ascii")
        return True
    except UnicodeEncodeError:
        return False
