"""Extract chosen sequences from the split MM-UAV archive without unpacking all of it.

SOURCE is either the base URL of the parts (read with HTTP ranges) or a folder that
already holds the needed parts. Python 3.10+, standard library only.

  python fetch_sequences.py probe  SOURCE
  python fetch_sequences.py index  SOURCE --cache DIR
  python fetch_sequences.py plan   SOURCE --cache DIR --seqs LIST.txt
  python fetch_sequences.py get    SOURCE --cache DIR --seqs LIST.txt --out DIR
"""
import argparse, collections, http.client, mmap, re, struct, sys, time, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SLACK = 1024                # room for a local extra field longer than expected
MERGE_GAP = 1 << 20         # read through gaps up to 1 MB instead of a new request
BLOCK = 32 << 20            # target size of one read
DIR_BLOCK = 8 << 20         # size of one read of the table of contents


class Source:
    """The parts, addressed as (disk, offset) or as one continuous file."""

    def __init__(self, base, stem, parts):
        self.base, self.remote = base, base.startswith("http")
        self.names = [f"{stem}.z{i:02d}" for i in range(1, parts)] + [f"{stem}.zip"]
        self.sizes = {}

    def _http(self, name, first, last):
        url = f"{self.base.rstrip('/')}/{name}?view=false"
        for attempt in range(6):
            try:
                req = urllib.request.Request(url, headers={"Range": f"bytes={first}-{last}"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    if r.status != 206:
                        sys.exit(f"STOP: {name} answered {r.status}, not 206. Ranges are not supported.")
                    total = int(r.headers["Content-Range"].rsplit("/", 1)[1])
                    data = r.read()
                if len(data) != min(last, total - 1) - first + 1:
                    raise OSError("short read")
                return data, total
            except (OSError, http.client.HTTPException) as err:
                if getattr(err, "code", None) in (401, 403, 404, 416) or attempt == 5:
                    raise
                time.sleep(2 ** attempt)

    def size(self, disk):
        if disk not in self.sizes:
            name = self.names[disk]
            self.sizes[disk] = (self._http(name, 0, 0)[1] if self.remote
                                else (Path(self.base) / name).stat().st_size)
        return self.sizes[disk]

    def read(self, disk, offset, length):
        """Read length bytes, continuing into the next parts when needed."""
        out = []
        while length > 0 and disk < len(self.names):
            n = min(length, self.size(disk) - offset)
            if n > 0:
                if self.remote:
                    out.append(self._http(self.names[disk], offset, offset + n - 1)[0])
                else:
                    with open(Path(self.base) / self.names[disk], "rb") as f:
                        f.seek(offset)
                        out.append(f.read(n))
                length -= n
            disk, offset = disk + 1, 0
        return b"".join(out)


def directory(src):
    """Return (entries, size, disk, offset) of the central directory."""
    last = len(src.names) - 1
    tail_len = min(src.size(last), 1 << 17)
    tail = src.read(last, src.size(last) - tail_len, tail_len)
    i = tail.rfind(b"PK\x05\x06")
    if i < 0:
        sys.exit("STOP: no end-of-directory record. Wrong file or wrong part count.")
    ndisk, cd_disk, _, n, size, off = struct.unpack("<HHHHII", tail[i + 4:i + 20])
    j = tail.rfind(b"PK\x06\x07", 0, i)
    if j >= 0:
        d64, o64, total = struct.unpack("<IQI", tail[j + 4:j + 20])
        rec = src.read(d64, o64, 56)
        if rec[:4] != b"PK\x06\x06":
            sys.exit("STOP: bad zip64 record")
        ndisk, cd_disk, _, n, size, off = struct.unpack("<IIQQQQ", rec[16:56])
    if ndisk != last:
        sys.exit(f"STOP: the archive says it has {ndisk + 1} parts, not {last + 1}")
    return n, size, cd_disk, off


def show(text, done, total, state={"last": -1}):
    """One changing line in a window; in a log file one line for every 10%."""
    if sys.stdout.isatty():
        print(f"\r{text} ", end="" if done < total else "\n", flush=True)
    elif 10 * done // total != state["last"]:
        state["last"] = 10 * done // total
        print(text, flush=True)


def cache_directory(src, cache, workers):
    cache.mkdir(parents=True, exist_ok=True)
    n, size, disk, off = directory(src)
    path = cache / "central_directory.bin"
    if not path.exists() or path.stat().st_size != size:
        tmp = path.with_suffix(".part")
        done = tmp.stat().st_size if tmp.exists() else 0

        def piece(start):
            d, o = disk, off + start
            while o >= src.size(d):
                o, d = o - src.size(d), d + 1
            return src.read(d, o, min(DIR_BLOCK, size - start))

        # Pieces are fetched in parallel and written in order, so a restart can continue.
        with open(tmp, "ab") as f, ThreadPoolExecutor(workers) as pool:
            for chunk in pool.map(piece, range(done, size, DIR_BLOCK)):
                f.write(chunk)
                f.flush()
                done += len(chunk)
                show(f"directory {done >> 20} of {size >> 20} MB", done, size)
        tmp.replace(path)
    return path, n


def entries(path, expected):
    """Yield (name, method, crc, csize, usize, disk, offset) for every file."""
    count = 0
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        p = 0
        while p + 46 <= len(m) and m[p:p + 4] == b"PK\x01\x02":
            method, = struct.unpack_from("<H", m, p + 10)
            crc, cs, us, nl, xl, cl, disk = struct.unpack_from("<IIIHHHH", m, p + 16)
            off, = struct.unpack_from("<I", m, p + 42)
            name = m[p + 46:p + 46 + nl].decode("utf-8", "replace")
            x, end = p + 46 + nl, p + 46 + nl + xl
            while x + 4 <= end:
                tag, ln = struct.unpack_from("<HH", m, x)
                if tag == 1:
                    q = x + 4
                    if us == 0xFFFFFFFF: us, = struct.unpack_from("<Q", m, q); q += 8
                    if cs == 0xFFFFFFFF: cs, = struct.unpack_from("<Q", m, q); q += 8
                    if off == 0xFFFFFFFF: off, = struct.unpack_from("<Q", m, q); q += 8
                    if disk == 0xFFFF: disk, = struct.unpack_from("<I", m, q)
                x += 4 + ln
            p = end + cl
            count += 1
            if not name.endswith("/"):
                yield name, method, crc, cs, us, disk, off
    if count != expected:
        sys.exit(f"STOP: read {count} directory entries, expected {expected}")


def wanted(path, n, seqs):
    found, parents = [], collections.defaultdict(set)
    for e in entries(path, n):
        parts = e[0].split("/")
        for k, part in enumerate(parts[:-1]):
            if part in seqs and k and parts[k - 1].lower() == "test":
                found.append(e)
                parents[part].add("/".join(parts[:k]))
                break
    missing = sorted(seqs - parents.keys())
    if missing or any(len(v) > 1 for v in parents.values()):
        sys.exit(f"STOP: missing {missing} or found in two places. Run index and check the layout.")
    return found


def blocks(items):
    """Group files that lie close together into single reads."""
    items = sorted(items, key=lambda e: (e[5], e[6]))
    group, first, last = [], 0, 0
    for e in items:
        a = (e[5] << 40) + e[6]          # part number and offset in one number
        b = a + 30 + len(e[0].encode()) + SLACK + e[3]
        if group and (a - last > MERGE_GAP or b - first > BLOCK):
            yield group, first, last
            group = []
        if not group:
            first, last = a, b
        group.append((e, a))
        last = max(last, b)
    if group:
        yield group, first, last


def extract(src, job, out):
    group, first, last = job
    data = src.read(first >> 40, first & ((1 << 40) - 1), last - first)
    for (name, method, crc, cs, us, _, _), a in group:
        p = a - first
        if data[p:p + 4] != b"PK\x03\x04":
            raise RuntimeError(f"no file header at the expected place: {name}")
        nl, xl = struct.unpack_from("<HH", data, p + 26)
        q = p + 30 + nl + xl
        raw = data[q:q + cs]
        if method not in (0, 8):
            raise RuntimeError(f"compression method {method} is not supported: {name}")
        body = zlib.decompress(raw, -15) if method == 8 else raw
        if len(body) != us or zlib.crc32(body) != crc:
            raise RuntimeError(f"checksum differs: {name}")
        if name.startswith(("/", "\\")) or ":" in name or ".." in re.split(r"[/\\]", name):
            raise RuntimeError(f"unsafe path: {name}")
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_name(target.name + ".part")
        tmp.write_bytes(body)
        tmp.replace(target)
    return len(group), last - first


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["probe", "index", "plan", "get"])
    ap.add_argument("source")
    ap.add_argument("--stem", default="MMMUAV")
    ap.add_argument("--parts", type=int, default=36)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--seqs", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    src = Source(a.source, a.stem, a.parts)
    if a.action == "probe":
        n, size, disk, off = directory(src)
        t = time.time()
        got = len(src.read(0, 0, min(64 << 20, src.size(0))))
        print(f"ranges work: {n} entries, directory {size / 1e6:.0f} MB in part "
              f"{src.names[disk]}, speed {got / 1e6 / (time.time() - t):.1f} MB/s")
        return
    path, n = cache_directory(src, a.cache, a.workers)
    if a.action == "index":
        tree = collections.Counter()
        for e in entries(path, n):
            parts = e[0].split("/")
            tree[re.sub(r"\d+", "#", "/".join(parts[:-1]))] += 1
        for k, v in tree.most_common(40):
            print(f"{v:>9}  {k}")
        return
    seqs = set(a.seqs.read_text().split())
    items = wanted(path, n, seqs)
    jobs = list(blocks(items))
    print(f"{len(seqs)} sequences, {len(items)} files, {sum(e[3] for e in items) / 1e9:.2f} GB, "
          f"{len(jobs)} reads")
    if a.action == "plan":
        used = set()
        for _, first, last in jobs:
            d, end = first >> 40, last & ((1 << 40) - 1)
            used |= {d, d + 1} if end >= src.size(d) and d + 1 < len(src.names) else {d}
        print("parts used:", *(src.names[d] for d in sorted(used)))
        return
    todo = []
    for g, f, l in jobs:
        if any(not (a.out / e[0]).exists() or (a.out / e[0]).stat().st_size != e[4] for e, _ in g):
            todo.append((g, f, l))
    done, start = 0, time.time()
    with ThreadPoolExecutor(a.workers) as pool:
        for files, size in pool.map(lambda j: extract(src, j, a.out), todo):
            done += 1
            left = (time.time() - start) / done * (len(todo) - done)
            show(f"read {done} of {len(todo)}, about {left / 60:.0f} min left", done, len(todo))
            (a.cache / "progress.json").write_text(
                f'{{"stage": "download", "done": {done}, "total": {len(todo)}, '
                f'"percent": {100 * done // len(todo)}, "seconds_left": {left:.0f}}}')
    print(f"\nOK: {len(items)} files present and checked")


if __name__ == "__main__":
    main()
