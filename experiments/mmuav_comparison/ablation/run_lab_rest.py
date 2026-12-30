"""OGAA OFF and ADFM OFF on chosen sequences, with a checked backup of every finished sequence.

  python run_lab_rest.py run    --backup DIR          the 81 sequences after the first 40
  python run_lab_rest.py run    --backup DIR --seqs 0335,0408
  python run_lab_rest.py status --backup DIR          what is finished and what is next; changes nothing

Detections and tracks are made by mmuav_eval.ablation_network and written to --work. As soon as a
sequence is finished, its files are copied to --backup, read back and compared (SHA256). The same
command continues a stopped run: finished sequences are skipped, and sequences that are only in the
backup are copied back first. Nothing in the backup is ever deleted.
Afterwards, score_lab.py makes the tables. The pictures must be on this computer
(python -m mmuav_eval.fetch_sequences, or python -m mmuav_eval.experiments).
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from mmuav_eval import ablation_network as net  # noqa: E402
from mmuav_eval.common import CAMERAS, OUTPUTS, fixed_list, sequence_list, write_json  # noqa: E402
from mmuav_eval.detect import detection_file, load_detections  # noqa: E402
from mmuav_eval.run import expected_length, track_file  # noqa: E402


def now():
    return time.strftime("%d %b %Y %H:%M")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files(name):
    """The files of one finished sequence, relative to the work folder: both runs, both cameras."""
    out, here = [], Path()
    for r in net.RUNS:
        for c in CAMERAS:
            out += [detection_file(here / r, name, c), *(track_file(here / r, net.TRACK, c, name, k) for k in ("tracks_full", "tracks_scored"))]
        out.append(here / r / "done" / f"{name}.json")      # last: this file says that the others are complete
    return out


def intact(work, name):
    """Finished, readable and complete. A shutdown can leave a cut file behind."""
    if not net.finished(work, name):
        return False
    try:
        for r in net.RUNS:
            info = json.loads((work / r / "done" / f"{name}.json").read_text(encoding="utf-8"))
            for c in CAMERAS:
                rows = track_file(work / r, net.TRACK, c, name).read_text(encoding="ascii").count("\n")
                if len(load_detections(detection_file(work / r, name, c))) != expected_length(name) or rows != info[c]["track_rows"]:
                    return False
        return True
    except Exception:       # whatever cannot be read is not finished
        return False


def copy(src, dst):
    """Copy, read back, compare. Returns the SHA256."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    tmp.write_bytes(src.read_bytes())
    want = sha(src)
    if sha(tmp) != want:
        raise OSError(f"the copy of {src.name} is not equal")
    os.replace(tmp, dst)
    return want


class Backup:
    def __init__(self, work, folder):
        self.work, self.folder, self.file = work, folder, folder / "progress.json"
        self.done = json.loads(self.file.read_text(encoding="utf-8"))["done"] if self.file.exists() else {}
        self.problems = {}

    def save(self, name):
        for attempt in (1, 2):
            try:
                sums = {f.as_posix(): copy(self.work / f, self.folder / f) for f in files(name)}
                break
            except OSError as err:
                self.problems[name] = str(err)
                print(f"{now()} backup of {name}, try {attempt}: {err}", flush=True)
                time.sleep(2)
        else:
            return False
        self.problems.pop(name, None)
        self.done[name] = {"time": now(), "frames": expected_length(name), "sha256": sums}
        write_json(self.file, {"done": self.done})
        print(f"{now()} {name} saved and checked, {len(self.done)} in the backup", flush=True)
        return True

    def restore(self, name):
        """Bring a sequence back from the backup, for example after the drive with the work folder was erased."""
        try:
            for f, want in self.done[name]["sha256"].items():
                if copy(self.folder / f, self.work / f) != want:
                    raise OSError(f"{f} has changed since the backup")
            return intact(self.work, name)
        except OSError as err:
            print(f"{now()} {name} cannot be taken from the backup ({err}); it is run again", flush=True)
            return False


def run(a, names):
    b = Backup(a.work, a.backup)
    a.backup.mkdir(parents=True, exist_ok=True)
    for n in names:
        here = intact(a.work, n)
        if not here and n in b.done:
            here = b.restore(n)
        if not here:                                        # run again: without the marker it counts as open
            for r in net.RUNS:
                (a.work / r / "done" / f"{n}.json").unlink(missing_ok=True)
        elif n not in b.done:
            b.save(n)
    left = names
    for attempt in range(3):
        left = net.run_names(left, a.work, a.workers, on_done=b.save)
        if not left:
            break
        print(f"{now()} not finished: {', '.join(left)}", flush=True)
    for n in list(b.problems):
        b.save(n)
    missing = [n for n in names if n not in b.done]
    print(f"{now()} " + (f"STOPPED: {len(missing)} of {len(names)} sequences are missing, the same command continues" if missing
                         else f"FINISHED: all {len(names)} sequences are run, saved and checked"), flush=True)
    return bool(missing)


def status(a, names):
    b = Backup(a.work, a.backup)
    here = [n for n in names if intact(a.work, n)]
    print(f"{len(names)} sequences: {len(here)} finished here, {sum(n in b.done for n in names)} in the backup")
    print(f"next: {next((n for n in names if n not in here and n not in b.done), 'none')}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["run", "status"])
    ap.add_argument("--backup", type=Path, required=True, help="folder for the checked copies, best on another drive")
    ap.add_argument("--work", type=Path, default=OUTPUTS / "lab_rest", help="folder for the new detections and tracks")
    ap.add_argument("--seqs", default="rest", help="numbers with commas, or 40, 121, or rest (the 81 after the first 40)")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    a.work, a.backup = a.work.resolve(), a.backup.resolve()
    names = sequence_list("rest_seqs.txt") if a.seqs == "rest" else fixed_list(int(a.seqs)) if a.seqs in ("40", "121") else a.seqs.split(",")
    unknown = set(names) - set(fixed_list(121))
    if unknown:
        raise SystemExit(f"STOP: not in the test set: {', '.join(sorted(unknown))}")
    return int({"run": run, "status": status}[a.action](a, names))


if __name__ == "__main__":
    sys.exit(main())
