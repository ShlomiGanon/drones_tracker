"""Repeat the experiments on MM-UAV with one command: the comparison of the trackers and the whole ablation.

  python -m mmuav_eval.experiments plan   --seqs 0335
  python -m mmuav_eval.experiments run    --seqs 0335                 one sequence
  python -m mmuav_eval.experiments run    --seqs 0335,0408            several sequences
  python -m mmuav_eval.experiments run    --seqs 40                   the first 40 of the fixed list
  python -m mmuav_eval.experiments run    --seqs 121                  the whole test set
  python -m mmuav_eval.experiments check  --seqs 0335                 shows that every switch works in both cameras

--steps compare,ablation   what to run (default: both; the ablation needs the detections of the comparison)
--workers N                processes at the same time (default 2; each needs about 230 MB of graphics memory)
--out DIR                  another folder for the results

compare:  downloads the pictures that are missing, makes the detections once, and runs MMA-SORT, BoT-SORT
          and OC-SORT on the same detections, plus two extra rows (see configs/competitors.json).
ablation: MMA-SORT with one part switched off per run. Six runs use the saved detections. OGAA OFF and
          ADFM OFF change the detector, so they make new detections; they are switched off at inference,
          not retrained.
The scores come from the authors' evaluation toolkit. The same command continues a stopped run.
"""
import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

from .common import CAMERAS, DATA, OUTPUTS, PKG, ROOT, fixed_list, toolkit_dir, write_json
from .run import competitors, expected_length, run_stage, track_file

IMAGES = "https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/resolve/master"
STEPS = ("compare", "ablation")
FULL = "mmasort"


def pick(text):
    """'40', '121' or sequence numbers with commas -> (names, short name of the choice)."""
    text = text.replace(" ", "")
    if text in ("40", "121"):
        return fixed_list(int(text)), text
    every, names = fixed_list(121), list(dict.fromkeys(x for x in text.split(",") if x))
    wrong = [x for x in names if x not in every]
    if wrong or not names:
        raise SystemExit(f"These are not sequences of the MM-UAV test set: {', '.join(wrong) or '(nothing was typed)'}.\n"
                         "Type numbers with four digits, for example 0335, or 40, or 121.")
    return names, "_".join(names) if len(names) <= 4 else f"{len(names)}_sequences_from_{names[0]}"


def have_pictures(name):
    """All pictures of all three cameras are on this computer."""
    folder = DATA / "MMMUAV" / "test" / name
    n = expected_length(name)
    return all(len(list((folder / d).glob("*.jpg"))) == n for d in ("rgb_frame", "ir_frame", "event_frame"))


def ablation_entries(out):
    """The six runs that use the saved detections: {folder: (title, entry for the switchable tracker)}."""
    from .ablation import entry
    from .ablation_six import RUNS, title
    return {r[0]: (title(r[0]), entry(r[0], r[1], out, title(r[0]))) for r in RUNS}


def plan(a, names):
    missing = [n for n in names if not have_pictures(n)]
    frames = sum(expected_length(n) for n in names)
    lines = [f"Sequences: {len(names)} ({', '.join(names[:6])}{', ...' if len(names) > 6 else ''}), {frames} frames",
             f"Pictures to download (needs the internet): {len(missing)} sequences" if missing else "The pictures are already here",
             "Comparison: MMA-SORT, BoT-SORT, OC-SORT and two extra rows"]
    if "ablation" in a.steps:
        lines.append("Ablation: 8 runs of MMA-SORT, each with one part switched off")
    return "\n".join([*lines, f"Results: {a.out}"])


def get_pictures(names):
    missing = [n for n in names if not have_pictures(n)]
    if not missing:
        return
    print(f"\n--- Pictures: {len(missing)} sequences from ModelScope (the first time also the table of contents of the archive)", flush=True)
    cache = DATA / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    wanted = cache / "wanted.txt"
    wanted.write_text("\n".join(missing))
    for _ in range(3):
        r = subprocess.run([sys.executable, "-u", str(PKG / "fetch_sequences.py"), "get", IMAGES, "--cache", str(cache), "--seqs", str(wanted), "--out", str(DATA)])
        if r.returncode == 0:
            break
        print("the download stopped, it is continued", flush=True)
    left = [n for n in missing if not have_pictures(n)]
    if left:
        raise SystemExit(f"STOP: the pictures of {', '.join(left[:5])} could not be downloaded completely. They come from modelscope.cn, so this needs the internet.")


def check_data(names):
    from .check_data import check
    bad = [f"{n}: {b}" for n in names for b in check(n)[2]]
    if bad:
        raise SystemExit("STOP: the data is not as expected\n" + "\n".join(bad))
    print(f"data checked: {len(names)} sequences, pictures and labels as in the toolkit", flush=True)


def settings(a, names):
    """What was run, and on what. Written once for each start."""
    import cv2
    import numpy
    import torch
    git = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if (ROOT / ".git").exists() else ""
    version = ROOT / "version.txt"      # written by INSTALL.bat of the portable version
    if not git and version.exists():
        git = version.read_text(encoding="ascii").split()[1]
    path = a.out / "settings.json"
    old = json.loads(path.read_text(encoding="utf-8"))["starts"] if path.exists() else []
    write_json(path, {"sequences": names, "competitors": list(competitors().values()), "starts": [*old, {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": a.steps, "workers": a.workers, "git_commit": git,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none", "toolkit": toolkit_dir().name,
        "versions": {"python": platform.python_version(), "torch": torch.__version__, "numpy": numpy.__version__, "opencv": cv2.__version__}}]})


def must(ok, what):
    if not ok:
        raise SystemExit(f"STOP: {what} did not finish. The reason is shown above. The same command continues.")


def compare(a, names):
    from .scoreboard import score_runs, write_tables
    print("\n--- Detections", flush=True)
    must(run_stage("detect", a.out, names, a.workers), "the detection")
    trackers = {FULL: "MMA-SORT", **{s: e["short_name"] + ("" if e["role"] == "main" else " (extra row)") for s, e in competitors().items()}}
    for slug, name in trackers.items():
        print(f"\n--- Tracker: {name}", flush=True)
        must(run_stage("track", a.out, names, a.workers, slug=slug), name)
    print("\n--- Scores of the comparison", flush=True)
    total, single = score_runs({s: (a.out, s) for s in trackers}, names, a.workers)
    print(write_tables(a.out, "COMPARISON", f"Comparison of the trackers on MM-UAV, {len(names)} of 121 test sequences",
                       ["Our own run. All trackers read the same saved detections of the authors' detector.",
                        "The extra rows are not main results: BoT-SORT with its picture crops as shipped, and OC-SORT with the detector's threshold 0.3."],
                       trackers, total, single, names), flush=True)


def ablation(a, names):
    from . import ablation_network as net
    from .scoreboard import score_runs, write_tables
    folder = a.out / "ablation"
    titles, where = {FULL: "Full model"}, {FULL: (a.out, FULL)}
    for run, (name, entry) in ablation_entries(a.out).items():
        print(f"\n--- Ablation: {name}", flush=True)
        must(run_stage("track", folder, names, a.workers, slug=run, entry=entry), name)
        titles[run], where[run] = name, (folder, run)
    print("\n--- Ablation: OGAA OFF and ADFM OFF, with new detections", flush=True)
    must(not net.run_names(names, folder, a.workers), "OGAA OFF and ADFM OFF")
    for run in net.RUNS:
        titles[run], where[run] = f"{net.RUNS[run][2]} OFF", (folder / run, net.TRACK)
    print("\n--- Scores of the ablation", flush=True)
    for run in list(titles)[1:]:
        n = {c: sum(track_file(*where[run], c, s).read_bytes() != track_file(a.out, FULL, c, s).read_bytes() for s in names) for c in CAMERAS}
        print(f"{titles[run]}: tracks differ from the full model in {n['rgb']} colour and {n['ir']} thermal sequences of {len(names)}")
    total, single = score_runs(where, names, a.workers)
    print(write_tables(a.out, "ABLATION", f"Ablation of MMA-SORT on MM-UAV, {len(names)} of 121 test sequences",
                       ["Our own run. Each run switches off one part in both cameras, and everything else stays ON.", "",
                        "- Appearance Re-ID OFF: Association2 is then also OFF, because it uses only appearance.",
                        "- Association3 OFF: new tracks are confirmed by plain IoU only. Without this stage no new track could ever be confirmed.",
                        f"- OGAA OFF and ADFM OFF: {net.LABEL}. They have new detections; the other runs use the detections of the full model. {net.WARNING}"],
                       titles, total, single, names), flush=True)


def check(a, names):
    """Counts the real calls of every part, and compares the detector switches with the authors' own network."""
    must((a.out / FULL).is_dir(), "the comparison (run it first)")
    py, one = [sys.executable, "-u", "-X", "utf8", "-m"], names[0]
    ok = subprocess.run([*py, "mmuav_eval.ablation_six", "reach", "--base", str(a.out), "--seq", one], cwd=ROOT).returncode == 0
    ok &= subprocess.run([*py, "mmuav_eval.ablation_network", "check", "--base", str(a.out), "--temp", str(a.out / "check"), "--seqs", one], cwd=ROOT).returncode == 0
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["plan", "run", "check"])
    ap.add_argument("--seqs", required=True, help="sequence numbers with commas, or 40, or 121")
    ap.add_argument("--steps", default=",".join(STEPS))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--json", action="store_true", help="for the window of START.bat")
    a = ap.parse_args()
    try:
        a.steps = [s for s in STEPS if s in a.steps.split(",")]
        if not a.steps:
            raise SystemExit("--steps must be compare, ablation or both")
        names, short = pick(a.seqs)
        a.out = (a.out or OUTPUTS / f"experiments_{short}").resolve()
        text = plan(a, names)
    except SystemExit as err:
        print(json.dumps({"ok": False, "text": str(err)}) if a.json else err)
        return 2
    if a.action == "plan":
        print(json.dumps({"ok": True, "text": text}) if a.json else text)
        return 0
    if a.action == "check":
        return check(a, names)
    print(text, flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    get_pictures(names)
    check_data(names)
    settings(a, names)
    if "compare" in a.steps:
        compare(a, names)
    if "ablation" in a.steps:
        must((a.out / FULL).is_dir(), "the comparison (it is needed first)")
        ablation(a, names)
    print(f"\nFinished in {(time.time() - start) / 60:.0f} minutes.\nRESULTS={a.out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
