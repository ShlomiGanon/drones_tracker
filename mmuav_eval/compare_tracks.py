"""Compare two track files on the labelled frames: same frames, same boxes, same IDs.

  python -m mmuav_eval.compare_tracks FILE_A FILE_B
"""
import sys


def rows(path):
    out = {}
    for line in open(path):
        p = line.strip().split(",")
        if int(p[0]) % 20 == 1:
            out.setdefault((int(p[0]), *(f"{float(v):.2f}" for v in p[2:6])), []).append(int(p[1]))
    return out


def compare(a, b):
    a, b = rows(a), rows(b)
    ids = {(x, y) for k in a.keys() & b.keys() for x, y in zip(sorted(a[k]), sorted(b[k]))}
    return {"rows_a": sum(map(len, a.values())), "rows_b": sum(map(len, b.values())),
            "same_boxes": sum(len(a[k]) for k in a.keys() & b.keys()),
            "identical": a == b, "id_pairs": sorted(ids),
            "one_to_one": len({x for x, _ in ids}) == len(ids) == len({y for _, y in ids})}


if __name__ == "__main__":
    r = compare(*sys.argv[1:3])
    print(r)
    sys.exit(0 if r["identical"] else 1)
