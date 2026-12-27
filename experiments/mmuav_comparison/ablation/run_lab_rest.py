"""RECONSTRUCTION. The rest of the OGAA OFF and ADFM OFF runs on the lab computer.

This is not the script that made the results. The original (local commit 92f59e3 on the lab
computer) was not available when this file was written on 27 Dec 2026 from the description of
that run. It was tested with stand-in detections only, never with the real detector.

  python run_lab_rest.py            run or continue; finished sequences are skipped
  python run_lab_rest.py start      the same in the background, independent of the window
  python run_lab_rest.py status     what is finished and what is next; changes nothing

The first 40 sequences were finished before with run_ogaa_adfm.py. This script runs the other 81:
first those that the second computer did not finish, then the rest, each group in the order of
rest_seqs.txt. Only the names are read from the second computer, never its results.
Detection and tracking are those of mmuav_eval.ablation_network, with its own worker.
After every sequence its files are copied to SAVED/ablation_work/lab_computer_rest, read back and
compared (SHA256); only then it is marked as done in progress.json. Nothing is ever deleted. If
progress.json there comes from the original script, this one stops and changes nothing.
"""
import argparse
import hashlib
import json
import multiprocessing as mp
import os
import queue
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mmuav_eval import ablation_network as net  # noqa: E402
from mmuav_eval.common import CAMERAS, sequence_list, write_json  # noqa: E402
from mmuav_eval.detect import detection_file, load_detections  # noqa: E402
from mmuav_eval.run import expected_length, track_file  # noqa: E402

NAME = "lab_computer_rest"
WRITER = "run_lab_rest.py, reconstruction"
START_METHOD = "spawn"
TRIES = 3
START, END = "<!-- lab computer: start -->", "<!-- lab computer: end -->"


def now():
    return time.strftime("%d %b %Y %H:%M")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def log_to(path):
    """Everything this process and its children print goes to the file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a", encoding="utf-8", buffering=1)
    os.dup2(f.fileno(), 1)
    os.dup2(f.fileno(), 2)
    sys.stdout = sys.stderr = f


# ---------------------------------------------------------------- which sequences, in which order
def order(saved):
    """(the 81 in the order of this run, how many of them the second computer did not finish)"""
    rest, listed = sequence_list("rest_seqs.txt"), saved / "ablation_work/second_computer_81/progress.json"
    try:
        there = set(json.loads(listed.read_text(encoding="utf-8"))["done"])
    except (OSError, ValueError, KeyError) as err:
        print(f"the list of the second computer cannot be read ({err!r}); the original order is used", flush=True)
        return rest, len(rest)
    first = [s for s in rest if s not in there]
    return first + [s for s in rest if s in there], len(first)


def files(work, name):
    """The files of one sequence: detections, tracks and marker of both runs and cameras."""
    out = []
    for r in net.RUNS:
        for c in CAMERAS:
            out += [detection_file(work / r, name, c), *(track_file(work / r, net.TRACK, c, name, k) for k in ("tracks_full", "tracks_scored"))]
        out.append(work / r / "done" / f"{name}.json")
    return out


def intact(work, name):
    """Finished, and not cut off by a shutdown: the files can be read and have the right length."""
    if not net.finished(work, name):
        return False
    try:
        n = expected_length(name)
        for r in net.RUNS:
            info = json.loads((work / r / "done" / f"{name}.json").read_text(encoding="utf-8"))
            if info["frames"] != n:
                return False
            for c in CAMERAS:
                rows = track_file(work / r, net.TRACK, c, name).read_text(encoding="ascii")
                if len(load_detections(detection_file(work / r, name, c))) != n or rows.count("\n") != info[c]["track_rows"] or "\0" in rows:
                    return False
        return True
    except Exception as err:        # an unreadable file is an unfinished sequence
        print(f"{name}: not complete ({err!r}), it is run again", flush=True)
        return False


# ---------------------------------------------------------------- backup
class Backup:
    def __init__(self, work, saved):
        self.work, self.saved, self.root = work, saved, saved / "ablation_work" / NAME
        self.file, self.failed_in_a_row = self.root / "progress.json", 0
        self.p = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {
            "written_by": WRITER, "order": None, "total": 81, "done": {}, "failures": {}, "partial": [], "last_good_backup": None}
        if self.p.get("written_by") != WRITER:
            raise SystemExit(f"STOP: {self.file} was written by another script, probably the original one. Nothing was changed.")

    def put(self, src):
        """Copy, read back, compare. Two tries."""
        rel, data = src.relative_to(self.work).as_posix(), src.read_bytes()
        dst, want, problem = self.root / rel, sha(data), "the copy is not equal"
        for _ in range(2):
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_name(dst.name + ".part")
                tmp.write_bytes(data)
                os.replace(tmp, dst)
                if sha(dst.read_bytes()) == want:
                    return rel, want, len(data)
            except OSError as err:
                problem = err
            time.sleep(2)
        raise RuntimeError(f"{rel}: {problem}")

    def sequence(self, name):
        with ThreadPoolExecutor(8) as pool:
            got = list(pool.map(self.put, files(self.work, name)))
        self.p["done"][name] = {"time": now(), "frames": expected_length(name), "bytes": sum(g[2] for g in got), "sha256": {g[0]: g[1] for g in got}}
        self.p["failures"].pop(name, None)
        self.p["last_good_backup"] = now()
        self.store()

    def store(self):
        write_json(self.file, self.p)
        sums = {k: h for d in self.p["done"].values() for k, h in d["sha256"].items()}
        (self.root / "SHA256SUMS.txt").write_text("".join(f"{h}  ./{k}\n" for k, h in sorted(sums.items())), encoding="ascii", newline="\n")

    def extras(self):
        """Settings of the two runs and the logs of this script."""
        for r in net.RUNS:
            if (self.work / r / "config.json").exists():
                self.put(self.work / r / "config.json")
        for f in sorted((self.work / NAME / "logs").glob("*.log")):
            (self.root / "logs").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, self.root / "logs" / f.name)

    def page(self, status, following, left=None):
        """The block of this run in SAVED/PROGRESS.md. The text around it is not changed."""
        path, n = self.saved / "PROGRESS.md", len(self.p["done"])
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        rows = [START, "# Progress: OGAA OFF and ADFM OFF on the lab computer", "", f"**{status}**", "", "| | |", "| --- | --- |",
                f"| Finished sequences, both runs and both cameras, all from the lab computer | {40 + n} of 121 (40 before, {n} of the 81) |",
                f"| Time left | {'about %.1f hours' % (left / 3600) if left else '-'} |",
                f"| Last good backup | {self.p['last_good_backup'] or 'none yet'} |",
                f"| Failures | {', '.join(sorted(self.p['failures'])) or 'none'} |", f"| Next sequence | {following or 'none'} |", f"| Written | {now()} |", "",
                f"OGAA and ADFM are {net.LABEL}. Files: `ablation_work/{NAME}`.", "", "To continue on this computer (finished sequences are skipped):", "",
                "```", f'"{sys.executable}" "{Path(__file__).resolve()}"', "```", END]
        a, b = old.find(START), old.find(END)
        block = "\n".join(rows)
        new = old[:a] + block + old[b + len(END):] if 0 <= a < b else block + ("\n\n" + old if old else "\n")
        path.write_text(new, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- the run
def lock(path):
    """Only one run at a time. Windows and Linux free the lock when the process ends."""
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("STOP: the run is already working") from None
    return f


def score(a, what):
    """score_lab.py in its own process, so that a problem there never stops the run."""
    log = a.work / NAME / "logs" / "score.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\n=== {now()} {what}\n")
        f.flush()
        return subprocess.Popen([sys.executable, str(Path(__file__).with_name("score_lab.py")), what, "--work", str(a.work), "--saved", str(a.saved),
                                 "--full", str(a.full)], stdout=f, stderr=subprocess.STDOUT, cwd=ROOT)


def run(a):
    held = lock(a.work / NAME / "run.lock")
    if a.log:
        log_to(a.work / NAME / "logs" / "run.log")
    print(f"\n=== {now()} run, {a.workers} workers", flush=True)
    before = [s for s in sequence_list() if not net.finished(a.work, s)]
    if before:
        raise SystemExit(f"STOP: {len(before)} of the first 40 sequences are not finished in {a.work}, for example {before[0]}")
    if not a.saved.is_dir():
        raise SystemExit(f"STOP: the backup folder {a.saved} does not exist")

    b = Backup(a.work, a.saved)
    names, first = order(a.saved)
    if b.p["order"]:                        # the order stays the same after a restart
        names = b.p["order"]
    else:
        b.p["order"] = names
        print(f"order: {first} sequences that the second computer did not finish, then {len(names) - first}", flush=True)
    done, length = b.p["done"], {s: expected_length(s) for s in names}
    to_save = [s for s in names if s not in done and intact(a.work, s)]
    todo = [s for s in names if s not in done and s not in to_save]
    b.store()
    print(f"{len(done)} of 81 done, {len(to_save)} only need a backup, {len(todo)} to run", flush=True)

    begin, frames, part, shown, scoring = time.time(), 0, {}, len(done) * 10 // 81, None
    following = lambda: next((s for s in names if s not in done), None)
    speed = lambda: (frames + sum(part.values())) / max(time.time() - begin, 1e-6)
    left = lambda: (sum(length[s] for s in todo) - frames - sum(part.values())) / speed() if speed() else None

    def save():
        nonlocal shown
        for name in list(to_save):
            try:
                b.sequence(name)
            except Exception as err:        # the run goes on; tried again after the next sequence
                b.failed_in_a_row += 1
                print(f"{now()} {'BACKUP FAILED AGAIN' if b.failed_in_a_row > 1 else 'backup problem'}, {name}: {err}", flush=True)
                return
            to_save.remove(name)
            b.failed_in_a_row = 0
            print(f"{now()} {name} saved and checked, {40 + len(done)} of 121", flush=True)
        if len(done) * 10 // 81 > shown:
            shown = len(done) * 10 // 81
            hours = f"about {left() / 3600:.1f} h left" if left() else "time left unknown"
            print(f"{now()} {shown * 10}%: {40 + len(done)} of 121 sequences, {speed():.1f} frames per second, {hours}, "
                  f"failures: {len(b.p['failures'])}, last good backup {b.p['last_good_backup']}", flush=True)

    def page(status):
        try:
            b.extras()
            b.page(status, following(), left())
        except Exception as err:
            print(f"{now()} progress page: {err}", flush=True)

    def partial():
        """Partial scores once at 50% and once at the time --score-at."""
        nonlocal scoring
        if scoring:
            if scoring.poll() is None:
                return
            print(f"{now()} partial scores: {'saved' if scoring.returncode == 0 else f'FAILED, code {scoring.returncode}, see score.log'}", flush=True)
            scoring = None
        due = [k for k, yes in (("50%", len(done) * 2 >= 81), (f"at {a.score_at}", bool(a.score_at) and time.strftime("%H:%M") >= a.score_at)) if yes]
        new = [k for k in due if k not in b.p["partial"]]
        if new and done and len(done) < 81:
            b.p["partial"] += new
            b.store()
            scoring = score(a, "partial")

    save()
    page("RUNNING")
    for attempt in range(TRIES):
        open_ = [s for s in todo if not intact(a.work, s)] if attempt else list(todo)
        if not open_:
            break
        if attempt:
            print(f"{now()} try {attempt + 1} of {TRIES} for {', '.join(open_)}", flush=True)
        ctx = mp.get_context(START_METHOD)
        jobs, events, k = ctx.Queue(), ctx.Queue(), min(a.workers, len(open_))
        for s in open_ + [None] * k:
            jobs.put(s)
        procs = [ctx.Process(target=net._worker, args=(a.work, jobs, events), daemon=True) for _ in range(k)]
        for p in procs:
            p.start()
        alive, last = k, 0
        while alive:
            try:
                what, name, info = events.get(timeout=5)
            except queue.Empty:
                what = None
                if not any(p.is_alive() for p in procs) and events.empty():
                    break
            if what == "frames":
                part[name] = info
            elif what == "exit":
                alive -= 1
            elif what == "done":
                part.pop(name, None)
                frames += info
                to_save.append(name)
                save()
            elif what == "failed":
                part.pop(name, None)
                b.p["failures"][name] = info.strip().splitlines()[-1][:200]
                b.store()
                print(f"{now()} FAILED {name}\n{info}", flush=True)
            if what in ("done", "failed") or time.time() - last > 300:
                last = time.time()
                page("RUNNING")
            partial()
        for p in procs:
            p.join()
        part.clear()
        lost = [s for s in open_ if s not in done and s not in to_save and intact(a.work, s)]
        if lost:                            # finished, but the process ended before it could say so
            to_save += lost
            save()

    for _ in range(3):                      # backups that did not work before
        if not to_save:
            break
        time.sleep(10)
        save()
    if scoring:
        scoring.wait()
        partial()
    missing = [s for s in names if s not in done]
    if missing:
        status = f"STOPPED: {len(missing)} of the 81 are not finished and saved; run the same command again"
    else:
        code = score(a, "final").wait()
        status = "ALL 121 SEQUENCES FINISHED, " + ("scored" if code == 0 else f"final scoring FAILED, code {code}, see score.log")
    print(f"{now()} {status}", flush=True)
    page(status)
    held.close()
    return 0 if status.endswith("scored") else 1


def start(a):
    """A hidden process started by Windows itself, so that it does not end with this window. Signing out ends it."""
    line = (f'"{sys.executable}" "{Path(__file__).resolve()}" run --log --work "{a.work}" --saved "{a.saved}" --full "{a.full}" '
            f'--workers {a.workers} --score-at "{a.score_at}"')
    quote = lambda s: "'" + str(s).replace("'", "''") + "'"
    script = ("$s = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
              f"$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{CommandLine={quote(line)}; CurrentDirectory={quote(ROOT)}; ProcessStartupInformation=$s}}; "
              "\"code $($r.ReturnValue), process $($r.ProcessId)\"; exit $r.ReturnValue")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip(), f"\nlog: {a.work / NAME / 'logs' / 'run.log'}")
    return r.returncode


def status(a):
    p = Backup(a.work, a.saved).p
    names = p["order"] or order(a.saved)[0]
    here = [s for s in names if s not in p["done"] and intact(a.work, s)]
    print(f"first 40 finished here: {sum(net.finished(a.work, s) for s in sequence_list())} of 40")
    print(f"the other 81: {len(p['done'])} finished and saved, {len(here)} finished but not saved yet, {81 - len(p['done']) - len(here)} missing")
    print(f"failures: {p['failures'] or 'none'}\nlast good backup: {p['last_good_backup'] or 'none yet'}")
    print(f"next sequence: {next((s for s in names if s not in p['done'] and s not in here), 'none')}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", nargs="?", choices=["run", "start", "status"], default="run")
    ap.add_argument("--work", type=Path, default=Path("D:/mmuav_work/ablation_work"), help="detections and tracks of the two runs")
    ap.add_argument("--saved", type=Path, default=Path("F:/saved"), help="backup folder")
    ap.add_argument("--full", type=Path, default=Path("D:/mmuav_work/outputs/20261224-1715_compare_121"), help="the finished run with the full model")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--score-at", default="", metavar="HH:MM", help="also make partial scores at this time of day (27 Dec: 15:25)")
    ap.add_argument("--log", action="store_true", help="write to the log file instead of the window")
    a = ap.parse_args()
    return {"run": run, "start": start, "status": status}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
