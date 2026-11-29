"""HOTA / MOTA / IDF1 for ONE MM-UAV test sequence, using the authors'
MM-UAV-Evaluation-ToolKit (this folder) and its ground truth.

    python evaluate_one_sequence.py --seq 0001 [--modality rgb|ir] [--result <tracks.txt>]

--result: a result file for that sequence (MOT format, e.g. tracks_rgb_defconv.txt
          from data\\output\\..., when the input was that dataset sequence).
          Default: the authors' published MMA-SORT-Def raw result for the sequence.

Reference (authors' MMA-SORT-Def, test sequence 0001, RGB, from the toolkit's
data/trackers/MMMUAV/MMA-SORT-Def/eval_results_rgb/drone_detailed.csv):
          HOTA 0.5546, MOTA 0.7433, IDF1 0.6815

Note: the authors' tracker writes results only for frames 1, 21, 41, ...;
the toolkit's ground truth follows the same protocol.
"""
import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))

OFFICIAL = {("0001", "rgb"): {"HOTA": 0.5546, "MOTA": 0.7433, "IDF1": 0.6815}}


def main():
    p = argparse.ArgumentParser(description="HOTA/MOTA/IDF1 for one MM-UAV test sequence (authors' toolkit).")
    p.add_argument("--seq", default="0001", help="test sequence id, e.g. 0001")
    p.add_argument("--modality", choices=["rgb", "ir"], default="rgb")
    p.add_argument("--result", default=None, help="result file (default: authors' MMA-SORT-Def raw result)")
    a = p.parse_args()

    from mmuav_adapter import shims

    shims.install(repo_on_path=False, filter_build_prints=False)  # NumPy aliases for the toolkit
    import trackeval

    bench = f"MMMUAV{a.modality}"
    gt_root = HERE / "data" / "gt" / "MMMUAV"
    gt_seq = gt_root / f"{bench}-test" / a.seq / "gt" / "gt.txt"
    if not gt_seq.is_file():
        print(f"ERROR: no ground truth for sequence {a.seq} ({gt_seq})")
        return 1
    sub = f"track_results_{a.modality}"
    result = Path(a.result) if a.result else HERE / "data" / "trackers" / "MMMUAV" / "MMA-SORT-Def" / sub / f"{a.seq}.txt"
    if not result.is_file():
        print(f"ERROR: result file not found: {result}")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="mmuav_eval_"))
    try:
        (tmp / "trackers" / "candidate" / sub).mkdir(parents=True)
        shutil.copy2(result, tmp / "trackers" / "candidate" / sub / f"{a.seq}.txt")
        eval_cfg = trackeval.Evaluator.get_default_eval_config()
        eval_cfg.update({"USE_PARALLEL": False, "PRINT_CONFIG": False, "PRINT_RESULTS": False,
                         "OUTPUT_SUMMARY": False, "OUTPUT_DETAILED": False, "PLOT_CURVES": False,
                         "TIME_PROGRESS": False, "DISPLAY_LESS_PROGRESS": True})
        ds_cfg = trackeval.datasets.MotChallenge2DBox.get_default_dataset_config()
        ds_cfg.update({"GT_FOLDER": str(gt_root), "TRACKERS_FOLDER": str(tmp / "trackers"),
                       "OUTPUT_FOLDER": str(tmp / "out"), "BENCHMARK": bench, "SPLIT_TO_EVAL": "test",
                       "TRACKER_SUB_FOLDER": sub, "TRACKERS_TO_EVAL": ["candidate"],
                       "SEQ_INFO": {a.seq: None}, "PRINT_CONFIG": False})
        eval_cfg["GT_FOLDER"] = ds_cfg["GT_FOLDER"]
        metrics_cfg = {"METRICS": ["HOTA", "CLEAR", "Identity"], "THRESHOLD": 0.5}
        evaluator = trackeval.Evaluator(eval_cfg)
        metrics = [trackeval.metrics.HOTA(metrics_cfg), trackeval.metrics.CLEAR(metrics_cfg),
                   trackeval.metrics.Identity(metrics_cfg)]
        res, _ = evaluator.evaluate([trackeval.datasets.MotChallenge2DBox(ds_cfg)], metrics)
        r = res["MotChallenge2DBox"]["candidate"][a.seq]["drone"]
        hota = float(r["HOTA"]["HOTA"].mean())
        mota = float(r["CLEAR"]["MOTA"])
        idf1 = float(r["Identity"]["IDF1"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"sequence {a.seq} ({a.modality}), result {result}")
    print(f"HOTA {hota:.4f}   MOTA {mota:.4f}   IDF1 {idf1:.4f}")
    ref = OFFICIAL.get((a.seq, a.modality))
    if ref and not a.result:
        ok = all(abs(v - ref[k]) < 5e-5 for k, v in (("HOTA", hota), ("MOTA", mota), ("IDF1", idf1)))
        print(f"official: HOTA {ref['HOTA']}   MOTA {ref['MOTA']}   IDF1 {ref['IDF1']}  -> {'MATCH' if ok else 'DIFFERENT'}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    sys.exit(main())
