"""Check the downloaded sequences against the toolkit: frame counts, image sizes, numbering, labels."""
import sys
from concurrent.futures import ProcessPoolExecutor

from .common import CAMERAS, fixed_list, toolkit_dir
from .run import expected_length
from .sequences import load_sequence, read_image

SIZES = {"rgb": (360, 640), "ir": (512, 640), "event": (260, 346)}


def rows(path):
    return sorted(tuple(int(float(v)) for v in r.split(",")[:6]) for r in open(path) if r.strip())


def check(name):
    bad = []
    seq = load_sequence(name)
    if seq.length != expected_length(name):
        bad.append(f"{seq.length} images, the toolkit says {expected_length(name)}")
    if [int(p.stem) for p in seq.frames["rgb"]] != list(range(1, seq.length + 1)):
        bad.append("file names are not 1 to N")
    for c, size in SIZES.items():
        for k in (0, seq.length // 2, seq.length - 1):
            shape = read_image(seq.frames[c][k]).shape[:2]
            if shape != size:
                bad.append(f"{c} frame {k + 1} is {shape}")
    for c in CAMERAS:
        theirs = toolkit_dir() / "data" / "gt" / "MMMUAV" / f"MMMUAV{c}-test" / name / "gt" / "gt.txt"
        if rows(theirs) != rows(seq.folder / f"gt_{c}" / "gt.txt"):
            bad.append(f"{c} labels differ from the toolkit")
    return name, seq.length, bad


def main():
    with ProcessPoolExecutor(12) as pool:
        res = list(pool.map(check, fixed_list(int(sys.argv[1]) if len(sys.argv) > 1 else 40)))
    for name, n, bad in res:
        for b in bad:
            print(name, b)
    print(f"{len(res)} sequences, {sum(n for _, n, _ in res)} frames, {sum(bool(b) for *_, b in res)} with problems")
    return any(b for *_, b in res)


if __name__ == "__main__":
    sys.exit(main())
