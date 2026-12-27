"""The 81 sequences of rest_seqs.txt in three versions: full model, OGAA OFF and ADFM OFF.

  python run81.py start            start or continue in the background, independent of the window
  python run81.py run              the same in this window
  python run81.py status           finished sequences, failures and the next sequence
  python run81.py test --seq 0335 --to DIR     one sequence whose images are on disk, no backup

Every sequence: download, detection and tracking of both cameras in all versions, backup to
SAVED/ablation_work/second_computer_81, then the images are deleted. A sequence is done when
all its files were read back from there and are correct (SHA256); it is then listed in
progress.json. Results only go to SAVED, never code, images or weights.
The detector, tracker and settings are those of mmuav_eval; nothing is changed here.
"""
import argparse
import ctypes
import hashlib
import json
import math
import multiprocessing as mp
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mmuav_eval.common import CAMERAS, DATA, WORK, sequence_list, write_json  # noqa: E402
from mmuav_eval.detect import detection_file, load_detections  # noqa: E402
from mmuav_eval.run import expected_length, keep_labelled, track_file  # noqa: E402

URL = "https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/resolve/master"
VERSIONS = {"FULL_MODEL": "full", "OGAA_OFF": "OGAA_OFF", "ADFM_OFF": "ADFM_OFF"}   # folder -> name in mmuav_eval.network
NAME, TRACK = "second_computer_81", "tracker"
LOCAL = WORK / NAME
AHEAD = 6                       # sequences downloaded ahead of the run
KEEP_FREE = 5 << 30             # no new download below this free space on the work drive
SMALL = 100 << 20               # below this free space on SAVED, detections are not copied
PARTIAL = (27, 54)              # partial scores after so many finished sequences
START, END = "<!-- second computer: start -->", "<!-- second computer: end -->"


def now():
    return time.strftime("%d %b %Y %H:%M")


def free(path):
    """Free bytes for this user. shutil.disk_usage ignores the quota of a network drive."""
    n = ctypes.c_ulonglong()
    if not ctypes.windll.kernel32.GetDiskFreeSpaceExW(str(path), ctypes.byref(n), None, None):
        raise OSError(f"cannot read the free space of {path}")
    return n.value


def environment():
    """Temporary files and caches stay in the work folder, for this process and its children only."""
    for k, d in {"TEMP": "tmp", "TMP": "tmp", "TORCH_HOME": "cache/torch"}.items():
        (WORK / d).mkdir(parents=True, exist_ok=True)
        os.environ[k] = str(WORK / d)
    os.environ["PYTHONDONTWRITEBYTECODE"], os.environ["PYTHONWARNINGS"] = "1", "ignore"


def log_to(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a", encoding="utf-8", buffering=1)
    os.dup2(f.fileno(), 1)
    os.dup2(f.fileno(), 2)
    sys.stdout = sys.stderr = f


# ---------------------------------------------------------------- one sequence
def process(name, out, detector, tracker, tell=lambda n: None):
    """Detection of all versions in one pass, then tracking. The marker files are written last."""
    import torch
    from mmuav_eval.network import save
    from mmuav_eval.sequences import images, load_sequence

    s, start, found = load_sequence(name), time.time(), {v: [] for v in VERSIONS}
    for n, (rgb, ir) in enumerate(images(s.frames["rgb"], s.frames["ir"]), 1):
        boxes = detector.frame(rgb, ir, tuple(VERSIONS.values()))
        for v, k in VERSIONS.items():
            found[v].append(boxes[k])
        if n % 50 == 0:
            tell(n)
    if not s.length == expected_length(name) == len(found["FULL_MODEL"]):
        raise RuntimeError(f"{name}: {s.length} images, the toolkit says {expected_length(name)}")
    seconds, info = round(time.time() - start, 1), {}
    for v in VERSIONS:
        save(out / v, name, found[v])
        info[v] = {"version": v, "sequence": name, "frames": s.length, "detection_seconds_all_versions": seconds}
        for k, c in enumerate(CAMERAS):
            t = tracker.run_sequence(s, load_detections(detection_file(out / v, name, c)), c, track_file(out / v, TRACK, c, name))
            keep_labelled(out / v, TRACK, c, name)
            info[v][c] = {"boxes": sum(len(f[k]) for f in found[v]), "track_rows": t.rows, "tracking_seconds": t.seconds}
    for v in VERSIONS:
        write_json(out / v / "done" / f"{name}.json", {**info[v], "peak_graphics_memory_MiB": round(torch.cuda.max_memory_reserved() / 2**20), "time": now()})


def tools():
    from mmuav_eval.adapters.mmasort import MmaSortAdapter
    from mmuav_eval.network import SwitchDetector
    return SwitchDetector(), MmaSortAdapter()


def worker(number, jobs, events):
    log_to(LOCAL / "logs" / f"worker_{number}.log")
    try:
        both = tools()
        while True:
            try:
                name = jobs.get(timeout=30)
            except queue.Empty:
                if not mp.parent_process().is_alive():
                    return
                continue
            if name is None:
                return
            try:
                process(name, LOCAL, *both, tell=lambda n: events.put(("frames", number, name, n)))
                events.put(("done", number, name, None))
            except Exception:
                events.put(("failed", number, name, traceback.format_exc()))
    except Exception:
        events.put(("broken", number, None, traceback.format_exc()))


# ---------------------------------------------------------------- images
class Images(threading.Thread):
    """Downloads the sequences in order, a few ahead of the run. Every file is checked by its CRC."""
    def __init__(self, names):
        super().__init__(daemon=True)
        self.names, self.ready, self.failed, self.waiting, self.seconds, self.bytes = list(names), queue.Queue(), queue.Queue(), 0, 0, 0
        self.lock = threading.Lock()

    def used(self):
        with self.lock:
            self.waiting -= 1

    def run(self):
        from mmuav_eval import fetch_sequences as f
        items = None
        for name in self.names:
            while self.waiting >= AHEAD or free(WORK) < KEEP_FREE:
                time.sleep(5)
            for attempt in range(6):
                try:
                    if items is None:
                        src = f.Source(URL, "MMMUAV", 36)
                        path, n = f.cache_directory(src, DATA / "cache", 8)
                        items = {}
                        for e in f.wanted(path, n, set(self.names)):
                            p = e[0].split("/")
                            items.setdefault(next(b for a, b in zip(p, p[1:]) if a.lower() == "test"), []).append(e)
                    t, need = time.time(), [e for e in items[name] if not (DATA / e[0]).exists() or (DATA / e[0]).stat().st_size != e[4]]
                    with ThreadPoolExecutor(6) as pool:
                        got = sum(size for _, size in pool.map(lambda j: f.extract(src, j, DATA), f.blocks(need)))
                    from mmuav_eval.check_data import check
                    bad = check(name)[2]
                    if bad:
                        raise RuntimeError(f"{name}: {bad}")
                    self.seconds, self.bytes = self.seconds + time.time() - t, self.bytes + got
                    with self.lock:
                        self.waiting += 1
                    self.ready.put(name)
                    break
                except BaseException as err:      # fetch_sequences stops with SystemExit
                    print(f"{now()} download of {name}, try {attempt + 1} of 6: {err!r}", flush=True)
                    time.sleep(min(300, 15 * 2 ** attempt))
            else:
                self.failed.put(name)


def delete_images(name):
    from mmuav_eval.sequences import load_sequence
    if name not in sequence_list("rest_seqs.txt"):
        raise RuntimeError(f"{name} is not one of the 81")
    try:
        folder = load_sequence(name).folder
    except RuntimeError:
        return
    shutil.rmtree(folder, ignore_errors=True)


# ---------------------------------------------------------------- backup
def sha(data):
    return hashlib.sha256(data).hexdigest()


def result_files(name):
    """Most important first: tracks and markers, then detections."""
    first = [track_file(LOCAL / v, TRACK, c, name, k) for v in VERSIONS for c in CAMERAS for k in ("tracks_scored", "tracks_full")]
    return first + [LOCAL / v / "done" / f"{name}.json" for v in VERSIONS], [detection_file(LOCAL / v, name, c) for v in VERSIONS for c in CAMERAS]


def finished_here(name):
    return all(p.exists() for part in result_files(name) for p in part)


class Backup:
    def __init__(self, saved):
        self.saved, self.root, self.file = saved, saved / "ablation_work" / NAME, saved / "ablation_work" / NAME / "progress.json"
        self.root.mkdir(parents=True, exist_ok=True)
        self.p = json.loads(self.file.read_text()) if self.file.exists() else {
            "order": "mmuav_eval/configs/rest_seqs.txt", "total": 81, "done": {}, "failures": {}, "detections_not_saved": [], "last_good_backup": None}
        self.failed_in_a_row = 0

    def put(self, src):
        """Copy, read back, compare. Two tries."""
        rel, data = src.relative_to(LOCAL).as_posix(), src.read_bytes()
        dst, want = self.root / rel, sha(data)
        for attempt in range(2):
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_name(dst.name + ".part")
                tmp.write_bytes(data)
                os.replace(tmp, dst)
                if sha(dst.read_bytes()) == want:
                    return rel, want, len(data)
            except OSError as err:
                problem = err
            else:
                problem = "the copy is not equal"
            time.sleep(2)
        raise RuntimeError(f"{rel}: {problem}")

    def sequence(self, name):
        first, boxes = result_files(name)
        room = free(self.saved) > SMALL
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(self.put, first)) + (list(pool.map(self.put, boxes)) if room else [])
        self.p["done"][name] = {"time": now(), "frames": expected_length(name), "bytes": sum(g[2] for g in got), "sha256": {g[0]: g[1] for g in got}}
        if not room:
            self.p["detections_not_saved"].append(name)
        self.p["failures"].pop(name, None)
        self.p["last_good_backup"], self.failed_in_a_row = now(), 0
        self.store()

    def store(self):
        write_json(self.file, self.p)
        sums = {k: h for d in self.p["done"].values() for k, h in d["sha256"].items()} | self.p.get("settings_sha256", {})
        (self.root / "SHA256SUMS.txt").write_text("".join(f"{h}  ./{k}\n" for k, h in sorted(sums.items())), encoding="ascii", newline="\n")

    def logs(self):
        for f in sorted((LOCAL / "logs").glob("*.log")):
            (self.root / "logs").mkdir(exist_ok=True)
            shutil.copyfile(f, self.root / "logs" / f.name)

    def page(self, status, left=None):
        """The block of this run in SAVED/PROGRESS.md. The text around it is not changed."""
        p, d = self.saved / "PROGRESS.md", self.p["done"]
        old = p.read_text(encoding="utf-8") if p.exists() else ""
        rows = [START, "# Progress: 81 sequences on the second computer", "", f"**{status}**", "", "| | |", "| --- | --- |",
                f"| Finished sequences (all three versions, both cameras, on F: and checked) | {len(d)} of 81 |",
                f"| Time left | {'about %.1f hours' % (left / 3600) if left else '-'} |", f"| Last good backup | {self.p['last_good_backup'] or 'none yet'} |",
                f"| Failures | {', '.join(sorted(self.p['failures'])) or 'none'} |", f"| Next sequence | {following(d) or 'none'} |", f"| Written | {now()} |", "",
                "Versions: FULL_MODEL, OGAA_OFF, ADFM_OFF. OGAA and ADFM are switched off at inference, not retrained. Files: `ablation_work/second_computer_81`.",
                "How to continue on an empty computer: `experiments/mmuav_comparison/RESTART.md` in the private GitHub repository `drones_tracker`, branch `feature/mmuav-comparison`.", END]
        a, b = old.find(START), old.find(END)
        new = "\n".join(rows) + ("\n\n" + old if a < 0 or b < 0 else old[b + len(END):])
        if a > 0:
            new = old[:a] + new
        p.write_text(new, encoding="utf-8", newline="\n")


def following(done):
    return next((s for s in sequence_list("rest_seqs.txt") if s not in done), None)


def settings(backup, workers):
    """What was run, once per code version."""
    import cv2
    import numpy
    import scipy
    import torch
    from mmuav_eval.adapters.mmasort import MmaSortAdapter
    git = lambda *x: subprocess.run(["git", "-C", str(ROOT), *x], capture_output=True, text=True, check=True).stdout.strip()
    if git("status", "--porcelain", "--", "mmuav_eval", "repo", "experiments"):
        raise SystemExit("STOP: the code has changes that are not committed")
    commit = git("rev-parse", "HEAD")
    write_json(LOCAL / "config.json", {
        "computer": "second computer", "written": now(), "git_commit": commit, "sequences": sequence_list("rest_seqs.txt"), "workers": workers,
        "versions": {"FULL_MODEL": "every system ON", "OGAA_OFF": "every alignment offset is zero; switched off at inference, not retrained",
                     "ADFM_OFF": "plain addition instead of the learned fusion weights; switched off at inference, not retrained"},
        "graphics_card": torch.cuda.get_device_name(0), "tracker_and_detector": MmaSortAdapter().describe(),
        "software": {"python": sys.version.split()[0], "torch": torch.__version__, "cuda": torch.version.cuda, "numpy": numpy.__version__,
                     "opencv": cv2.__version__, "scipy": scipy.__version__}})
    rel, h, _ = backup.put(LOCAL / "config.json")
    backup.p["settings_sha256"] = {rel: h}
    backup.p.setdefault("git_commits", [])
    if commit not in backup.p["git_commits"]:
        backup.p["git_commits"].append(commit)
    backup.store()


# ---------------------------------------------------------------- the run
def run(a):
    import msvcrt
    environment()
    LOCAL.mkdir(parents=True, exist_ok=True)
    lock = open(LOCAL / "run.lock", "a")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        raise SystemExit("STOP: the run is already working")
    if a.log:
        log_to(LOCAL / "logs" / "run.log")
    print(f"\n=== {now()} run, {a.workers} workers", flush=True)

    def event(text):                # one line per milestone, for a reader
        print(f"{now()} {text}", flush=True)
        with open(LOCAL / "events.log", "a", encoding="utf-8") as f:
            f.write(f"{now()} {text}\n")

    b = Backup(a.saved)
    settings(b, a.workers)
    order = sequence_list("rest_seqs.txt")
    done, length = b.p["done"], {s: expected_length(s) for s in order}
    to_save = [s for s in order if s not in done and finished_here(s)]
    todo = [s for s in order if s not in done and s not in to_save]
    event(f"started: {len(done)} of 81 done, {len(to_save)} only need a backup, {len(todo)} to run")
    images = Images(todo)
    images.start()
    ctx = mp.get_context("spawn")
    events, boxes, procs, busy, part = ctx.Queue(), {}, {}, {}, {}

    def launch(k):
        boxes[k] = ctx.Queue()
        procs[k] = ctx.Process(target=worker, args=(k, boxes[k], events), daemon=True)
        procs[k].start()
        busy.pop(k, None)

    for k in range(a.workers):
        launch(k)
    waiting, tries, given_up, scoring = [], {}, set(), None
    begin, frames, broken, last_page, retry = time.time(), 0, 0, 0, 0
    left = lambda: (sum(length[s] for s in order if s not in done) - sum(part.values())) * (time.time() - begin) / max(frames + sum(part.values()), 1)

    def failed(name, why):
        tries[name] = tries.get(name, 0) + 1
        b.p["failures"][name] = why.strip().splitlines()[-1][:200]
        event(f"FAILED {name}, try {tries[name]} of 3: {b.p['failures'][name]}")
        print(why, flush=True)
        if tries[name] < 3:
            waiting.append(name)
        else:
            given_up.add(name)
            images.used()

    def save():
        nonlocal retry
        for name in list(to_save):
            try:
                before = len(done)
                b.sequence(name)
                to_save.remove(name)
                delete_images(name)
                n = len(done)
                print(f"{now()} {name} saved and checked, {n} of 81", flush=True)
                if n == 3:
                    event(f"FIRST 3: {b.p['done'][name]['bytes'] / 1e6:.1f} MB for {name}, all 81 about {sum(d['bytes'] for d in done.values()) / n * 81 / 1e6:.0f} MB, "
                          f"free on the backup drive {free(b.saved) / 1e6:.0f} MB")
                if 10 * n // 81 > 10 * before // 81 or n == 3:
                    event(f"{100 * n / 81:.0f}%: {n} of 81 sequences, {(frames + sum(part.values())) / (time.time() - begin):.2f} frames per second, about {left() / 3600:.1f} h left, "
                          f"failures: {len(b.p['failures'])}, last good backup {b.p['last_good_backup']}")
            except Exception as err:
                b.failed_in_a_row += 1
                event(f"BACKUP PROBLEM {name}, {b.failed_in_a_row} in a row: {err}")
                break
        retry = time.time() + 120

    while len(done) + len(given_up) < 81:
        try:
            what, k, name, info = events.get(timeout=5)
        except queue.Empty:
            what = None
        if what == "frames":
            part[name] = info
        elif what in ("done", "failed"):
            part.pop(name, None)
            busy.pop(k, None)
            if what == "done":
                frames += length[name]
                images.used()
                to_save.append(name)
            else:
                failed(name, info)
        elif what == "broken":
            event(f"worker {k} could not start: {info.strip().splitlines()[-1]}")
        for k, p in procs.items():
            if not p.is_alive() and events.empty():
                broken += 1
                if k in busy:
                    part.pop(busy[k], None)
                    failed(busy[k], f"worker {k} ended with code {p.exitcode}")
                if broken > 12:
                    raise SystemExit("STOP: the workers ended too often")
                time.sleep(10)
                launch(k)
        while not images.failed.empty():
            name = images.failed.get()
            b.p["failures"][name] = "download failed"
            given_up.add(name)
            event(f"FAILED {name}: download")
        for k in procs:
            if k not in busy:
                try:
                    name = images.ready.get_nowait()
                except queue.Empty:
                    if not waiting:
                        continue
                    name = waiting.pop(0)
                busy[k] = name
                boxes[k].put(name)
        if to_save and (what == "done" or time.time() > retry):
            save()
        if time.time() - last_page > 300 or what == "done":
            last_page = time.time()
            try:
                b.logs()
                b.page("RUNNING", left())
            except OSError as err:
                print(f"{now()} progress page: {err}", flush=True)
        if scoring and scoring[1].poll() is not None:
            event(f"PARTIAL SCORES {scoring[0]}: " + ("saved" if scoring[1].returncode == 0 else f"failed, code {scoring[1].returncode}, see score.log"))
            scoring = None
        for n in PARTIAL:
            if len(done) >= n and str(n) not in b.p.get("partial", []) and not scoring:
                b.p.setdefault("partial", []).append(str(n))
                scoring = (n, score(b.saved, "partial"))
    for q in boxes.values():
        q.put(None)
    for p in procs.values():
        p.join(60)
    if scoring:
        scoring[1].wait()
    b.store()
    if len(done) == 81:
        code = score(b.saved, "final").wait()
        event(f"ALL 81 FINISHED, final scoring code {code}")
        status = "ALL 81 SEQUENCES FINISHED, " + ("scored; the last checks are still to do" if code == 0 else "final scoring FAILED, see logs/score.log")
    else:
        status = f"STOPPED with {len(given_up)} failed sequences; run the same command again"
        event(status)
    b.logs()
    b.page(status)
    return len(done) != 81


def score(saved, what):
    with open(LOCAL / "logs" / "score.log", "a", encoding="utf-8") as f:
        f.write(f"\n=== {now()} {what}\n")
        f.flush()
        return subprocess.Popen([sys.executable, str(Path(__file__).with_name("score81.py")), what, "--saved", str(saved)], stdout=f, stderr=f)


def start(a):
    """A hidden process started by Windows itself, so that it does not end with this window. No task or service is made."""
    line = f'"{sys.executable}" "{Path(__file__).resolve()}" run --log --saved "{a.saved}" --workers {a.workers}'
    quote = lambda s: "'" + str(s).replace("'", "''") + "'"
    script = ("$s = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
              f"$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{CommandLine={quote(line)}; CurrentDirectory={quote(ROOT)}; ProcessStartupInformation=$s}}; "
              "\"code $($r.ReturnValue), process $($r.ProcessId)\"; exit $r.ReturnValue")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip(), f"\nlog: {LOCAL / 'logs' / 'run.log'}")
    return r.returncode


def status(a):
    p = Backup(a.saved).p
    print(f"{len(p['done'])} of 81 done, last good backup {p['last_good_backup']}, failures {p['failures'] or 'none'}, next sequence {following(p['done'])}")


def test(a):
    environment()
    process(a.seq, a.to.resolve(), *tools(), tell=lambda n: n % 500 == 0 and print(f"{n} frames", flush=True))
    print("finished", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["start", "run", "status", "test"])
    ap.add_argument("--saved", type=Path, default=Path("F:/saved"))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--seq", default="0335")
    ap.add_argument("--to", type=Path)
    a = ap.parse_args()
    return {"start": start, "run": run, "status": status, "test": test}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
