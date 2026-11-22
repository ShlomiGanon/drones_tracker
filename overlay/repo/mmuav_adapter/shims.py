"""Run-time shims. Call install() before importing any of the authors' modules.

Each shim fixes one reason the authors' code does not run as shipped on
Windows / a modern Python. Nothing in the authors' tree is changed.

1. NumPy aliases     np.float/np.int/np.bool/np.object were removed in NumPy 1.24;
                     the tracker uses np.float (ma_sort_event.py, matching.py).
2. cython_bbox       tracker/matching.py imports cython_bbox.bbox_overlaps, which
                     needs a C compiler on Windows. A pure-NumPy version with the
                     same formula is registered in sys.modules.
3. yolo_pafpn2       yolox/models/__init__.py and yolox2.py import
                     yolox.models.yolo_pafpn2, which is not in the repo. An import
                     hook serves it as an alias of yolo_pafpn2_base.YOLOPAFPN2 (the
                     class Exp2.get_model uses and the stage-1 checkpoint matches).
                     The hook is a fallback: if the real file ever exists, it wins.
4. Unused imports    fast_reid.fast_reid_interfece and tracker.gmc are imported by
                     the tracker modules but never used on the run path (their only
                     uses are commented out). They get stub modules. matplotlib gets
                     a fallback stub only when it is not installed.
5. torch.load        exp files call bare torch.load(); on a PC without CUDA this
                     fails for checkpoints saved on GPU. Default map_location="cpu"
                     when CUDA is absent. weights_only defaults to False (torch>=2.6
                     changed the default; these are the authors' checkpoints).
6. Console           UTF-8 stdout/stderr (the authors print emoji, which crash
                     legacy code pages); the build-time per-layer emoji listing of
                     exp.get_model() is silenced. Warnings and errors stay visible.
"""
import importlib.abc
import importlib.machinery
import importlib.util
import io
import os
import sys
import types

_INSTALLED = False
SUPPRESSED_LINES = 0


# ---------------------------------------------------------------- 1. NumPy
def _numpy_aliases():
    import warnings

    import numpy as np

    for name, value in (("float", float), ("int", int), ("bool", bool), ("object", object)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # the probe itself warns on NumPy 1.24-1.26
            try:
                getattr(np, name)
                continue
            except AttributeError:
                pass
        setattr(np, name, value)


# ---------------------------------------------------------------- 2. cython_bbox
def bbox_overlaps(boxes, query_boxes):
    """Pure-NumPy equivalent of cython_bbox.bbox_overlaps.

    boxes: (N, 4) x1,y1,x2,y2   query_boxes: (K, 4)   -> (N, K) IoU, with the
    original '+1' pixel convention.
    """
    import numpy as np

    boxes = np.asarray(boxes, dtype=np.float64).reshape(-1, 4)
    query_boxes = np.asarray(query_boxes, dtype=np.float64).reshape(-1, 4)
    n, k = boxes.shape[0], query_boxes.shape[0]
    if n == 0 or k == 0:
        return np.zeros((n, k), dtype=np.float64)
    q_area = (query_boxes[:, 2] - query_boxes[:, 0] + 1) * (query_boxes[:, 3] - query_boxes[:, 1] + 1)
    b_area = (boxes[:, 2] - boxes[:, 0] + 1) * (boxes[:, 3] - boxes[:, 1] + 1)
    iw = np.minimum(boxes[:, None, 2], query_boxes[None, :, 2]) - np.maximum(boxes[:, None, 0], query_boxes[None, :, 0]) + 1
    ih = np.minimum(boxes[:, None, 3], query_boxes[None, :, 3]) - np.maximum(boxes[:, None, 1], query_boxes[None, :, 1]) + 1
    valid = (iw > 0) & (ih > 0)
    inter = np.where(valid, iw * ih, 0.0)
    ua = b_area[:, None] + q_area[None, :] - inter
    out = np.where(valid, inter / np.where(valid, ua, 1.0), 0.0)
    return out


def bbox_overlaps_reference(boxes, query_boxes):
    """Line-by-line transcription of the original Cython loop (for verification)."""
    import numpy as np

    N, K = boxes.shape[0], query_boxes.shape[0]
    overlaps = np.zeros((N, K), dtype=np.float64)
    for k in range(K):
        box_area = (query_boxes[k, 2] - query_boxes[k, 0] + 1) * (query_boxes[k, 3] - query_boxes[k, 1] + 1)
        for n in range(N):
            iw = min(boxes[n, 2], query_boxes[k, 2]) - max(boxes[n, 0], query_boxes[k, 0]) + 1
            if iw > 0:
                ih = min(boxes[n, 3], query_boxes[k, 3]) - max(boxes[n, 1], query_boxes[k, 1]) + 1
                if ih > 0:
                    ua = float((boxes[n, 2] - boxes[n, 0] + 1) * (boxes[n, 3] - boxes[n, 1] + 1) + box_area - iw * ih)
                    overlaps[n, k] = iw * ih / ua
    return overlaps


def _cython_bbox():
    mod = types.ModuleType("cython_bbox")
    mod.bbox_overlaps = bbox_overlaps
    mod.__file__ = __file__
    mod.__doc__ = "mmuav_adapter: pure-NumPy replacement for cython_bbox"
    sys.modules["cython_bbox"] = mod


# ---------------------------------------------------------------- 3/4. import hooks
class _StubLoader(importlib.abc.Loader):
    def __init__(self, builder):
        self.builder = builder

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        self.builder(module)


class _Finder(importlib.abc.MetaPathFinder):
    def __init__(self, builders):
        self.builders = builders

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.builders:
            is_pkg = fullname == "matplotlib"
            spec = importlib.machinery.ModuleSpec(fullname, _StubLoader(self.builders[fullname]), is_package=is_pkg)
            if is_pkg:
                spec.submodule_search_locations = []
            return spec
        return None


def _build_yolo_pafpn2(module):
    from yolox.models.yolo_pafpn2_base import YOLOPAFPN2

    module.YOLOPAFPN2 = YOLOPAFPN2
    module.__doc__ = "mmuav_adapter alias: yolox.models.yolo_pafpn2 -> yolo_pafpn2_base"


class _Unused:
    """Placeholder for a class that is imported but never used on the run path."""

    _name = "unused"

    def __init__(self, *a, **k):
        raise RuntimeError(
            f"{self._name} is stubbed by mmuav_adapter (not used by MMA-SORT on the run path)."
        )


def _build_fast_reid_iface(module):
    module.FastReIDInterface = type("FastReIDInterface", (_Unused,), {"_name": "FastReIDInterface"})


def _build_gmc(module):
    module.GMC = type("GMC", (_Unused,), {"_name": "GMC"})


def _build_matplotlib(module):
    module.__version__ = "0+mmuav-stub"


def _build_pyplot(module):
    def _unused(*a, **k):
        raise RuntimeError("matplotlib is stubbed by mmuav_adapter (not installed, not used on the run path)")

    module.__getattr__ = lambda name: _unused


def _import_hooks():
    # Always-on stubs go to the front of sys.meta_path.
    sys.meta_path.insert(0, _Finder({
        "fast_reid.fast_reid_interfece": _build_fast_reid_iface,
        "tracker.gmc": _build_gmc,
    }))
    # Fallbacks go to the end: used only when the normal import finds nothing.
    sys.meta_path.append(_Finder({
        "yolox.models.yolo_pafpn2": _build_yolo_pafpn2,
        "matplotlib": _build_matplotlib,
        "matplotlib.pyplot": _build_pyplot,
    }))


# ---------------------------------------------------------------- 5. torch.load
def _torch_load():
    import torch

    if getattr(torch.load, "_mmuav_wrapped", False):
        return
    original = torch.load

    def load(*args, **kwargs):
        if "map_location" not in kwargs and len(args) < 2 and not torch.cuda.is_available():
            kwargs["map_location"] = "cpu"
        kwargs.setdefault("weights_only", False)
        return original(*args, **kwargs)

    load._mmuav_wrapped = True
    load.__wrapped__ = original
    torch.load = load


# ---------------------------------------------------------------- 6. console
_SILENCED_PREFIXES = ("❄", "\U0001F525", "Will not train these layers:", "Will train these layers:")


class _LineFilter(io.TextIOBase):
    """Drops the per-layer listing printed by the exp files' get_model()."""

    def __init__(self, stream):
        self.stream = stream
        self.buf = ""
        self.last_suppressed = False

    def writable(self):
        return True

    def write(self, s):
        global SUPPRESSED_LINES
        self.buf += s
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            if line.strip() and line.lstrip().startswith(_SILENCED_PREFIXES):
                SUPPRESSED_LINES += 1
                self.last_suppressed = True
                continue
            if not line.strip() and self.last_suppressed:
                continue  # blank separator inside the silenced listing
            self.last_suppressed = False
            self.stream.write(line + "\n")
        return len(s)

    def flush(self):
        self.stream.flush()

    @property
    def encoding(self):
        return getattr(self.stream, "encoding", "utf-8")

    def fileno(self):
        return self.stream.fileno()

    def isatty(self):
        return self.stream.isatty()


def _console(filter_build_prints=True):
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for name in ("stdout", "stderr"):
        s = getattr(sys, name)
        if hasattr(s, "reconfigure"):
            try:
                s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    if filter_build_prints and not isinstance(sys.stdout, _LineFilter):
        sys.stdout = _LineFilter(sys.stdout)


# ---------------------------------------------------------------- entry point
def install(repo_on_path=True, filter_build_prints=True):
    """Install every shim (idempotent)."""
    global _INSTALLED
    if _INSTALLED:
        return
    _console(filter_build_prints)
    if repo_on_path:
        from .paths import REPO

        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
    _numpy_aliases()
    _cython_bbox()
    _import_hooks()
    _torch_load()
    _INSTALLED = True


def summary():
    return (
        "shims: numpy aliases, cython_bbox (pure NumPy), yolox.models.yolo_pafpn2 -> yolo_pafpn2_base, "
        "stubs: fast_reid.fast_reid_interfece, tracker.gmc (+ matplotlib fallback), torch.load cpu default, UTF-8 console"
    )
