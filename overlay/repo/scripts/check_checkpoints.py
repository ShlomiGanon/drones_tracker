"""Verify the 5 weight files.

    python scripts\\check_checkpoints.py [--weights-dir DIR] [--no-hash]

1. SHA256 and size of every file against checksums.txt
2. strict loads through the authors' code with the shims (0 missing, 0 unexpected):
     - DefConv final model   exp yolox_s_2_def-tuning-fusion-head.py
     - STN final model       exp yolox_s_2_stn-tuning-fusion-head.py
     - stage-1 two-stream    exp yolox_s_2_pretrain.py (Exp2 -> yolo_pafpn2_base)
     - ReID RGB / IR         tracker.Net.ReID_Net (num_classes 2915 / 2913, as the authors use)
"""
import argparse
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mmuav_adapter import shims  # noqa: E402

shims.install()
from mmuav_adapter import paths, runtime  # noqa: E402


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_hashes(wdir):
    ok = True
    lines = [l for l in paths.CHECKSUMS.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for line in lines:
        digest, size, rel = line.split(None, 2)
        rel_w = rel[len("weights/"):] if rel.startswith("weights/") else rel
        f = wdir / rel_w
        if not f.is_file():
            print(f"  MISSING  {rel}")
            ok = False
            continue
        s = f.stat().st_size
        d = sha256(f)
        good = d == digest and s == int(size)
        ok &= good
        print(f"  {'OK      ' if good else 'MISMATCH'} {rel}  {s} bytes  sha256 {d[:16]}...")
    if len(lines) != 5:
        print(f"  expected 5 entries in checksums.txt, found {len(lines)}")
        ok = False
    return ok


def strict(model, state, label):
    res = model.load_state_dict(state, strict=False)
    miss, unexp = len(res.missing_keys), len(res.unexpected_keys)
    good = miss == 0 and unexp == 0
    print(f"  {'OK  ' if good else 'FAIL'} {label}: missing={miss} unexpected={unexp}")
    if not good:
        print("       missing:", res.missing_keys[:5], " unexpected:", res.unexpected_keys[:5])
    return good


def check_loads(wdir):
    import torch

    mod = runtime.load_authors_module()
    ok = True
    old = os.getcwd()
    os.chdir(wdir)
    try:
        for variant in ("defconv", "stn"):
            v = paths.VARIANTS[variant]
            exp = mod.get_exp(str(v["exp_file"]), None)
            model = exp.get_model()
            ok &= strict(model, torch.load(v["ckpt"])["model"], f"{variant} final  {v['ckpt']}")
        exp = mod.get_exp(str(paths.STAGE1_EXP_FILE), None)
        model = exp.get_model()
        ok &= strict(model, torch.load(paths.STAGE1_CKPT)["model"], f"stage-1     {paths.STAGE1_CKPT}")
        from tracker.Net import ReID_Net

        for name, rel in paths.REID_CKPTS.items():
            net = ReID_Net(reid=True, num_classes=paths.REID_NUM_CLASSES[name])
            ok &= strict(net, torch.load(rel)["net_dict"], f"ReID {name:<6} {rel}")
    finally:
        os.chdir(old)
    return ok


def main():
    p = argparse.ArgumentParser(description="SHA256 + strict loads of the 5 checkpoints through the authors' code.")
    p.add_argument("--weights-dir", default=None)
    p.add_argument("--no-hash", action="store_true", help="skip the SHA256 check")
    a = p.parse_args()
    wdir = paths.weights_dir(a.weights_dir)
    print(f"weights: {wdir}")
    ok = True
    if not a.no_hash:
        print("SHA256 against checksums.txt:")
        ok &= check_hashes(wdir)
    print("strict loads (authors' exp code + shims):")
    try:
        ok &= check_loads(wdir)
    except Exception as e:
        import traceback

        traceback.print_exc()
        print(f"  ERROR: {e}")
        ok = False
    print("CHECK_CHECKPOINTS", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
