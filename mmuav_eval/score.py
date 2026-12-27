"""Score track files with the authors' evaluation toolkit (HOTA, CLEAR, Identity).

The toolkit is used unchanged. Each sequence is evaluated once and the toolkit's own
combine step makes the totals, so any subset of sequences can be totalled.
"""
import contextlib
import io
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import scipy.optimize  # noqa: F401  (must be imported before the aliases below)

from .common import toolkit_dir

FIELDS = ("HOTA", "DetA", "AssA", "MOTA", "IDF1", "IDSW", "FP", "FN")


def _toolkit():
    for name, value in (("float", float), ("int", int)):   # removed in NumPy 1.24
        if name not in np.__dict__:
            setattr(np, name, value)
    path = str(toolkit_dir())
    if path not in sys.path:
        sys.path.insert(0, path)
    import trackeval
    return trackeval


def _metrics(te):
    cfg = {"METRICS": ["HOTA", "CLEAR", "Identity"], "THRESHOLD": 0.5, "PRINT_CONFIG": False}
    return [te.metrics.HOTA(cfg), te.metrics.CLEAR(cfg), te.metrics.Identity(cfg)]


def evaluate_part(job):
    """job = (parent folder, tracker folder, sub folder, camera, sequences)."""
    parent, tracker, sub, camera, seqs = job
    te = _toolkit()
    with contextlib.redirect_stdout(io.StringIO()):
        data = te.datasets.MotChallenge2DBox({
            "TRACKERS_FOLDER": str(parent), "TRACKERS_TO_EVAL": [tracker], "BENCHMARK": f"MMMUAV{camera}",
            "TRACKER_SUB_FOLDER": sub, "SEQ_INFO": {s: None for s in seqs}, "PRINT_CONFIG": False})
        out = {}
        for s in seqs:
            raw = data.get_raw_seq_data(tracker, s)
            d = data.get_preprocessed_seq_data(raw, "drone")
            out[s] = {m.get_name(): m.eval_sequence(d) for m in _metrics(te)}
    return out


def combine(per_seq, seqs):
    te = _toolkit()
    with contextlib.redirect_stdout(io.StringIO()):
        return {m.get_name(): m.combine_sequences({s: per_seq[s][m.get_name()] for s in seqs}) for m in _metrics(te)}


def flat(res):
    h, c, i = res["HOTA"], res["CLEAR"], res["Identity"]
    return {"HOTA": 100 * float(np.mean(h["HOTA"])), "DetA": 100 * float(np.mean(h["DetA"])),
            "AssA": 100 * float(np.mean(h["AssA"])), "MOTA": 100 * float(c["MOTA"]),
            "IDF1": 100 * float(i["IDF1"]), "IDSW": int(c["IDSW"]), "FP": int(c["CLR_FP"]), "FN": int(c["CLR_FN"])}


def evaluate(runs, seqs, workers=6, chunk=10):
    """runs: {key: (parent, tracker, sub, camera)} -> {key: {seq: raw metric results}}"""
    jobs = [(k, (*r, seqs[a:a + chunk])) for k, r in runs.items() for a in range(0, len(seqs), chunk)]
    result = {k: {} for k in runs}
    with ProcessPoolExecutor(workers) as pool:
        for (k, _), part in zip(jobs, pool.map(evaluate_part, [j for _, j in jobs])):
            result[k].update(part)
    return result
