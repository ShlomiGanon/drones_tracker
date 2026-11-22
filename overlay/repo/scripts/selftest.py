"""Light self-test (no detection on real video).

    python scripts\\selftest.py [--variant defconv|stn|both] [--weights-dir DIR] [--device auto|cpu|gpu]

Checks, per variant:
  1. shims install and every module on the run path imports
  2. the detector is built by the authors' exp file and the final checkpoint
     loads strictly (0 missing, 0 unexpected keys)
  3. one forward pass on random tensors gives (1, 8400, 6) for RGB and IR
  4. both ReID models load (strict) and embed one random crop
Exit code 0 = PASS.
"""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mmuav_adapter import shims  # noqa: E402

shims.install()

from mmuav_adapter import paths, runtime  # noqa: E402


def check_variant(variant, wdir, device):
    import numpy as np
    import torch

    mod = runtime.load_authors_module()  # imports every run-path module
    v = paths.VARIANTS[variant]
    old = os.getcwd()
    os.chdir(wdir)
    try:
        exp = mod.get_exp(str(v["exp_file"]), None)
        t0 = time.time()
        model = exp.get_model()  # authors' code: also loads the stage-1 weights
        ckpt = torch.load(v["ckpt"], map_location="cpu")
        res = model.load_state_dict(ckpt["model"], strict=True)
        miss, unexp = len(res.missing_keys), len(res.unexpected_keys)
        print(f"[{variant}] strict load {v['ckpt']}: missing={miss} unexpected={unexp} ({time.time() - t0:.1f}s)")
        if miss or unexp:
            return False
        dev = torch.device("cuda" if device == "gpu" else "cpu")
        model = model.to(dev).eval()
        h, w = exp.test_size
        x1 = torch.rand(1, 3, h, w, device=dev)
        x2 = torch.rand(1, 3, h, w, device=dev)
        t0 = time.time()
        with torch.no_grad():
            out_rgb, out_ir = model(x1, x2)
        s1, s2 = tuple(out_rgb.shape), tuple(out_ir.shape)
        print(f"[{variant}] forward pass on random tensors: rgb {s1}, ir {s2} ({time.time() - t0:.1f}s)")
        if s1 != (1, 8400, 6) or s2 != (1, 8400, 6):
            return False

        from tracker.Extractor import Extractor

        ok = True
        for name, rel in paths.REID_CKPTS.items():
            ex = Extractor(model_path=rel, device=dev, num_classes=paths.REID_NUM_CLASSES[name])
            feat = ex([np.random.randint(0, 255, (40, 30, 3), dtype=np.uint8)])
            print(f"[{variant}] ReID {name}: feature {feat.shape}")
            ok &= feat.shape[0] == 1
        return ok
    finally:
        os.chdir(old)


def main():
    p = argparse.ArgumentParser(description="Light self-test: imports, strict checkpoint loads, one forward pass.")
    p.add_argument("--variant", choices=["defconv", "stn", "both"], default="both")
    p.add_argument("--weights-dir", default=None)
    p.add_argument("--device", choices=["auto", "cpu", "gpu"], default="auto")
    a = p.parse_args()
    wdir = paths.weights_dir(a.weights_dir)
    missing = [w for w in paths.REQUIRED_WEIGHTS if not (wdir / w).is_file()]
    if missing:
        print(f"FAIL: missing weights in {wdir}: {missing}")
        return 1
    import torch

    print(f"python {sys.version.split()[0]}  torch {torch.__version__}  cuda available: {torch.cuda.is_available()}")
    dev = runtime.resolve_device(a.device)
    variants = ["defconv", "stn"] if a.variant == "both" else [a.variant]
    ok = True
    for v in variants:
        try:
            r = check_variant(v, wdir, dev)
        except Exception as e:
            import traceback

            traceback.print_exc()
            print(f"[{v}] ERROR: {e}")
            r = False
        print(f"[{v}] {'PASS' if r else 'FAIL'}")
        ok &= r
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
