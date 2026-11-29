"""Choose the PyTorch build from nvidia-smi (standard library only).

    python scripts\\detect_gpu.py            human-readable report
    python scripts\\detect_gpu.py --variant  prints one word: cpu | cu118 | cu121 | cu124 | cu128

Rules (driver CUDA version from the nvidia-smi header, compute capability per GPU):
    no nvidia-smi / no GPU          -> cpu
    compute capability >= 12.0      -> cu128  (RTX 50-series, needs torch 2.7.1)
    driver CUDA >= 12.4             -> cu124
    driver CUDA >= 12.1             -> cu121
    driver CUDA >= 11.8             -> cu118
    otherwise                       -> cpu
"""
import argparse
import re
import shutil
import subprocess
import sys


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""


def detect():
    exe = shutil.which("nvidia-smi")
    info = {"nvidia_smi": exe, "cuda": None, "gpus": [], "variant": "cpu", "reason": ""}
    if not exe:
        info["reason"] = "nvidia-smi not found"
        return info
    rc, out = _run([exe])
    m = re.search(r"CUDA Version:\s*([0-9]+)\.([0-9]+)", out)
    if rc != 0 or not m:
        info["reason"] = "nvidia-smi did not report a CUDA version"
        return info
    cuda = (int(m.group(1)), int(m.group(2)))
    info["cuda"] = cuda
    rc, out = _run([exe, "--query-gpu=name,compute_cap,memory.total", "--format=csv,noheader"])
    for line in out.strip().splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 2:
            try:
                cc = float(parts[1])
            except ValueError:
                cc = None
            info["gpus"].append({"name": parts[0], "cc": cc, "memory": parts[2] if len(parts) > 2 else ""})
    if not info["gpus"]:
        info["reason"] = "no GPU listed"
        return info
    max_cc = max((g["cc"] or 0) for g in info["gpus"])
    if max_cc >= 12.0:
        v, why = "cu128", f"compute capability {max_cc} (RTX 50-series class)"
    elif cuda >= (12, 4):
        v, why = "cu124", f"driver CUDA {cuda[0]}.{cuda[1]}"
    elif cuda >= (12, 1):
        v, why = "cu121", f"driver CUDA {cuda[0]}.{cuda[1]}"
    elif cuda >= (11, 8):
        v, why = "cu118", f"driver CUDA {cuda[0]}.{cuda[1]}"
    else:
        v, why = "cpu", f"driver CUDA {cuda[0]}.{cuda[1]} is older than 11.8; update the NVIDIA driver"
    info["variant"], info["reason"] = v, why
    return info


def main():
    p = argparse.ArgumentParser(description="Choose the PyTorch build (cpu/cu118/cu121/cu124/cu128) from nvidia-smi.")
    p.add_argument("--variant", action="store_true", help="print only the variant word")
    p.add_argument("--installed", action="store_true",
                   help="print the build of the torch installed in THIS interpreter: cpu | cuXXX | none")
    a = p.parse_args()
    if a.installed:
        try:
            import torch

            v = torch.__version__
            print(v.split("+", 1)[1] if "+" in v else ("cpu" if not torch.version.cuda else "cu" + torch.version.cuda.replace(".", "")))
        except Exception:
            print("none")
        return 0
    info = detect()
    if a.variant:
        print(info["variant"])
        return 0
    print(f"nvidia-smi: {info['nvidia_smi'] or 'not found'}")
    if info["cuda"]:
        print(f"driver CUDA version: {info['cuda'][0]}.{info['cuda'][1]}")
    for g in info["gpus"]:
        print(f"GPU: {g['name']}  compute capability {g['cc']}  {g['memory']}")
    print(f"torch build: {info['variant']}  ({info['reason']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
