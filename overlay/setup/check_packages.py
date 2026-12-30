r"""Are the packages of a requirements file installed in this Python, in the right versions?

  python setup\check_packages.py requirements.txt

Prints what is missing and ends with code 1, or prints "ok". Nothing is loaded, so it is fast.
"""
import re
import sys
from importlib import metadata

wanted = [ln.split("#")[0].strip() for ln in open(sys.argv[1], encoding="utf-8")]
missing = []
for name, _, version in (w.partition("==") for w in wanted if w):
    try:
        if metadata.version(name) != version:
            missing.append(f"{name} {version} (found {metadata.version(name)})")
    except metadata.PackageNotFoundError:
        missing.append(f"{name} {version}")
if any(re.match(r"numpy==", w) for w in wanted):        # the main list: PyTorch is chosen for the graphics card
    for name in ("torch", "torchvision"):
        try:
            metadata.version(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
print("missing: " + ", ".join(missing) if missing else "ok")
sys.exit(bool(missing))
