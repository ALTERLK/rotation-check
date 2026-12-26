"""Download only release assets explicitly pinned in releases.lock.json."""

import argparse
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from engine import ASSET, BIN, LOCK, VERSIONS, binary, check_build, digest


def fetch(v):
    if ASSET not in LOCK[v]:
        raise ValueError("No release binary for this platform")
    out = binary(v)
    if out.exists():
        check_build(v)
        print("Already verified", v)
        return
    BIN.mkdir(exist_ok=True, parents=True)
    src = f"https://github.com/genshinsim/gcsim/releases/download/v{v}/{ASSET}"
    with NamedTemporaryFile(dir=BIN, delete=False) as f:
        path = Path(f.name)
    try:
        with urlopen(src, timeout=120) as stream, path.open("wb") as target:
            shutil.copyfileobj(stream, target)
        if digest(path) != LOCK[v][ASSET]:
            raise ValueError(f"Release integrity check failed: {v}")
        path.chmod(0o755)
        path.replace(out)
        print("Verified", v)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("version", choices=[*VERSIONS, "all"])
    arg = p.parse_args()
    for v in VERSIONS if arg.version == "all" else [arg.version]:
        fetch(v)
