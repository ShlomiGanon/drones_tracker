"""Package integrity check (no detection).

    python scripts\\check_package.py

1. compiles every .py file of ours and imports every module on the run path
2. runs --help on every entry script
3. verifies the default paths (and the MMUAV_WEIGHTS_DIR override)
4. verifies the pure-NumPy cython_bbox against the original formula
5. scans our files for hard-coded absolute paths
6. verifies that every authors' file is byte-identical to tag upstream-original
"""
import hashlib
import importlib
import os
import py_compile
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))
from mmuav_adapter import shims  # noqa: E402

shims.install(filter_build_prints=False)
from mmuav_adapter import paths, runtime  # noqa: E402

# our files / folders inside repo\ (everything else tracked by the tag is the authors')
OURS_TOP = {"mmuav_adapter", "scripts", "weights", "evaluation", ".venv", ".git", "setup.bat", "run_video.bat",
            "PREFLIGHT.bat", "requirements-portable.txt", "requirements-core.txt", "checksums.txt",
            ".gitattributes", "python_exe.txt", "PORTABLE_README.md"}
OUR_PY = sorted(list((REPO / "mmuav_adapter").glob("*.py")) + list((REPO / "scripts").glob("*.py"))
                + [REPO / "evaluation" / "evaluate_one_sequence.py"])
OUR_TEXT = OUR_PY + [REPO / f for f in ("setup.bat", "run_video.bat", "PREFLIGHT.bat", "requirements-portable.txt",
                                        "requirements-core.txt", "checksums.txt", ".gitattributes",
                                        "PORTABLE_README.md")]
# install-location candidates searched for, not package paths
ALLOWED_ABS = [r"C:\miniconda3", r"C:\anaconda3", r"C:\ffmpeg\bin", r"C:\Program Files"]
ENTRY_SCRIPTS = ["run_video.py", "selftest.py", "check_package.py", "check_checkpoints.py", "check_pipeline.py",
                 "make_test_video.py", "detect_gpu.py"]

results = []


def report(name, ok, detail=""):
    results.append((name, ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


# ------------------------------------------------------------------ 1
def check_compile_and_imports():
    bad = []
    for f in OUR_PY:
        try:
            py_compile.compile(str(f), doraise=True)
        except py_compile.PyCompileError as e:
            bad.append(f"{f.name}: {e.msg}")
    report(f"compile {len(OUR_PY)} .py files of ours", not bad, "; ".join(bad))

    mods = ["mmuav_adapter.paths", "mmuav_adapter.shims", "mmuav_adapter.runtime", "mmuav_adapter.tracker_run",
            "mmuav_adapter.mock_detector", "mediatools", "pickers", "run_video", "make_test_video", "detect_gpu",
            "yolox.models", "yolox.models.yolo_pafpn2", "yolox.models.yolo_pafpn2_def", "yolox.models.yolo_pafpn2_stn",
            "yolox.exp", "yolox.utils", "yolox.utils.visualize", "yolox.data.data_augment",
            "tracker.ma_sort_event", "tracker.ma_sort2_event", "tracker.matching", "tracker.Extractor",
            "tracker.Extractor_Event", "tracker.Net", "tracker.kalman_filter", "tracker.basetrack",
            "tracker.basetrack2", "tracker.tracking_utils.timer", "cython_bbox"]
    bad = []
    for m in mods:
        try:
            importlib.import_module(m)
        except Exception as e:
            bad.append(f"{m}: {type(e).__name__}: {e}")
    try:
        mod = runtime.load_authors_module()
        for v in paths.VARIANTS.values():
            mod.get_exp(str(v["exp_file"]), None)
        mod.get_exp(str(paths.STAGE1_EXP_FILE), None)
    except Exception as e:
        bad.append(f"authors' tracker / exp files: {e}")
    report(f"import {len(mods)} run-path modules + tools/masort-multi2-event.py + 3 exp files", not bad, "; ".join(bad))

    import yolox.models.yolo_pafpn2 as a
    import yolox.models.yolo_pafpn2_base as b

    report("yolox.models.yolo_pafpn2 is served as an alias of yolo_pafpn2_base.YOLOPAFPN2",
           a.YOLOPAFPN2 is b.YOLOPAFPN2 and not (REPO / "yolox" / "models" / "yolo_pafpn2.py").exists())


# ------------------------------------------------------------------ 2
def check_help():
    bad = []
    for s in ENTRY_SCRIPTS:
        r = run([sys.executable, "-X", "utf8", str(HERE / s), "--help"], cwd=str(REPO))
        if r.returncode != 0 or "usage" not in r.stdout.lower():
            bad.append(f"{s} (exit {r.returncode})")
    r = run([sys.executable, "-X", "utf8", "-m", "mmuav_adapter.tracker_run", "--help"], cwd=str(REPO))
    if r.returncode != 0 or "usage" not in r.stdout.lower():
        bad.append("mmuav_adapter.tracker_run")
    r = run([sys.executable, "-X", "utf8", str(REPO / "evaluation" / "evaluate_one_sequence.py"), "--help"], cwd=str(REPO))
    if r.returncode != 0 or "usage" not in r.stdout.lower():
        bad.append("evaluate_one_sequence.py")
    n = len(ENTRY_SCRIPTS) + 2
    report(f"--help on {n} entry scripts", not bad, "; ".join(bad))


# ------------------------------------------------------------------ 3
def check_paths():
    ok = (paths.ROOT == REPO.parent and paths.INPUT_DIR == paths.ROOT / "data" / "input"
          and paths.OUTPUT_DIR == paths.ROOT / "data" / "output" and paths.WORK_DIR == paths.ROOT / "data" / "work"
          and paths.INPUT_DIR.is_dir() and paths.OUTPUT_DIR.is_dir())
    old = os.environ.pop("MMUAV_WEIGHTS_DIR", None)
    try:
        default_ok = paths.weights_dir() == REPO / "weights"
        os.environ["MMUAV_WEIGHTS_DIR"] = str(paths.ROOT / "some_weights")
        env_ok = paths.weights_dir() == (paths.ROOT / "some_weights").resolve()
    finally:
        os.environ.pop("MMUAV_WEIGHTS_DIR", None)
        if old is not None:
            os.environ["MMUAV_WEIGHTS_DIR"] = old
    sample = str(paths.WORK_DIR / "w1" / "test" / "seq01" / "rgb_frame" / "000001.jpg")
    path_ok = sample.count("rgb") == 1 and paths.is_ascii(sample)
    report("default paths: root = parent of repo, data\\input, data\\output, data\\work, weights",
           ok and default_ok and env_ok and path_ok,
           f"root={paths.ROOT}; MMUAV_WEIGHTS_DIR override {'works' if env_ok else 'FAILS'}; "
           f"staging path ASCII with one 'rgb': {path_ok}")


# ------------------------------------------------------------------ 4
def check_bbox():
    import numpy as np

    rng = np.random.default_rng(0)
    worst = 0.0
    for _ in range(200):
        n, k = rng.integers(0, 12), rng.integers(0, 12)
        a = rng.uniform(0, 500, (n, 2))
        b = rng.uniform(0, 500, (k, 2))
        boxes = np.hstack([a, a + rng.uniform(-5, 120, (n, 2))])
        q = np.hstack([b, b + rng.uniform(-5, 120, (k, 2))])
        worst = max(worst, float(np.abs(shims.bbox_overlaps(boxes, q) - shims.bbox_overlaps_reference(boxes, q)).max(initial=0)))
    report("cython_bbox (pure NumPy) equals the original formula on 200 random cases", worst < 1e-12,
           f"max abs difference {worst:.1e}")


# ------------------------------------------------------------------ 5
def check_abs_paths():
    pat = re.compile(r"(?<![A-Za-z%])[A-Za-z]:[\\/][^\s\"'`]*|/mnt/\S*|/home/\S*")
    hits = []
    for f in OUR_TEXT:
        if not f.is_file():
            hits.append(f"{f.name}: missing")
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in pat.finditer(line):
                s = m.group(0)
                if any(line[m.start():].startswith(a) for a in ALLOWED_ABS):
                    continue
                if f.name == "check_package.py":
                    continue
                hits.append(f"{f.relative_to(REPO)}:{i}: {s}")
    report(f"no hard-coded absolute paths in {len(OUR_TEXT)} files of ours", not hits, "; ".join(hits[:10]))


# ------------------------------------------------------------------ 6
def _git():
    g = shutil.which("git")
    if g:
        return g
    for c in (Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd" / "git.exe",
              Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "cmd" / "git.exe"):
        if c.is_file():
            return str(c)
    return None


def blob_sha1(p):
    data = Path(p).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def tag_files_from_index():
    """Fallback without git: blob ids from .git\\index (valid while no authors' file is staged)."""
    raw = (REPO / ".git" / "index").read_bytes()
    sig, ver, n = struct.unpack(">4sLL", raw[:12])
    if sig != b"DIRC" or ver not in (2, 3):
        raise RuntimeError(f"unsupported index version {ver}")
    pos, out = 12, {}
    for _ in range(n):
        sha = raw[pos + 40:pos + 60].hex()
        flags = struct.unpack(">H", raw[pos + 60:pos + 62])[0]
        hdr = 62 + (2 if (ver == 3 and flags & 0x4000) else 0)
        end = raw.index(b"\0", pos + hdr)
        name = raw[pos + hdr:end].decode("utf-8")
        entry_len = end - pos + 1
        pos += (entry_len + 7) // 8 * 8
        out[name] = sha
    return out


def check_authors_untouched():
    git = _git()
    if git:
        r = run([git, "-C", str(REPO), "ls-tree", "-r", "upstream-original"])
        if r.returncode != 0:
            report("authors' files identical to upstream-original", False, r.stderr.strip())
            return
        tag = {}
        for line in r.stdout.splitlines():
            meta, path = line.split("\t", 1)
            tag[path] = meta.split()[2]
        source = "git tag upstream-original"
    else:
        tag = tag_files_from_index()
        source = ".git\\index (git not found)"
    present = absent = 0
    diff = []
    for path, sha in tag.items():
        f = REPO / path
        if not f.exists():
            absent += 1
            if not path.startswith("assets/"):
                diff.append(f"missing {path}")
            continue
        present += 1
        if blob_sha1(f) != sha:
            diff.append(f"changed {path}")
    added = []
    tracked_dirs = {p.split("/")[0] for p in tag if "/" in p}
    for top in sorted(tracked_dirs):
        if top in OURS_TOP or not (REPO / top).is_dir():
            continue
        for f in (REPO / top).rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                rel = f.relative_to(REPO).as_posix()
                if rel not in tag:
                    added.append(rel)
    for f in REPO.iterdir():
        if f.is_file() and f.name not in tag and f.name not in OURS_TOP:
            added.append(f.name)
    ok = not diff and not added
    report(f"authors' files byte-identical to upstream-original ({source})", ok,
           f"{present} files identical, {absent} excluded by sparse checkout (assets/)"
           + (f"; differences: {diff[:5]}" if diff else "") + (f"; files added to the authors' tree: {added[:5]}" if added else ""))
    if git:
        r = run([git, "-C", str(REPO), "diff", "--stat", "upstream-original", "--", "."]
                + [f":(exclude){p}" for p in sorted(OURS_TOP - {'.git', '.venv', 'weights', 'evaluation', 'python_exe.txt'})])
        report("git diff --stat upstream-original over the authors' files is empty", r.returncode == 0 and not r.stdout.strip(),
               r.stdout.strip()[:300])


def main():
    import argparse

    argparse.ArgumentParser(description="Package integrity check: compile/imports, --help, paths, "
                                        "cython_bbox, absolute-path scan, authors' files vs upstream-original.").parse_args()
    print(f"package root: {paths.ROOT}")
    for fn in (check_compile_and_imports, check_help, check_paths, check_bbox, check_abs_paths, check_authors_untouched):
        try:
            fn()
        except Exception as e:
            import traceback

            traceback.print_exc()
            report(fn.__name__, False, str(e))
    ok = all(r[1] for r in results)
    print(f"\nCHECK_PACKAGE {'PASS' if ok else 'FAIL'} ({sum(r[1] for r in results)}/{len(results)})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
