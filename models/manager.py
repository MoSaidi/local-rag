import fcntl
import hashlib
import json
import os
import shutil
import sys
import time
import tomllib
from pathlib import Path

import httpx

catalog = json.loads(Path(__file__).with_name("catalog.json").read_text())
root = Path(os.getenv("MODELS", ".local/models"))


def read_defaults():
    path = Path(__file__).resolve().parents[1] / "config" / "defaults.toml"
    with path.open("rb") as stream:
        return tomllib.load(stream)


def valid(p, f):
    if not p.is_file() or p.stat().st_size != f["size"]:
        return False
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == f["sha256"]


def installed(key, verify=False):
    return all(
        valid(root / key / n, f)
        if verify
        else (root / key / n).is_file() and (root / key / n).stat().st_size == f["size"]
        for n, f in catalog[key]["files"].items()
    )


def download(key, progress=lambda n: None):
    m = catalog[key]
    folder = root / key
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        total = sum(f["size"] for f in m["files"].values())
        done = 0
        for name, f in m["files"].items():
            path = folder / name
            path.parent.mkdir(exist_ok=True)
            if not valid(path, f):
                if shutil.disk_usage(root).free < f["size"] + 100000000:
                    raise ValueError("Insufficient disk space")
                tmp = path.with_suffix(".part")
                for attempt in range(4):
                    try:
                        url = f"https://huggingface.co/{m['repo']}/resolve/{m['revision']}/{name}"
                        with (
                            httpx.stream("GET", url, follow_redirects=True, timeout=90) as res,
                            tmp.open("wb") as file,
                        ):
                            res.raise_for_status()
                            for chunk in res.iter_bytes(1024 * 1024):
                                file.write(chunk)
                                if file.tell() > f["size"]:
                                    raise ValueError("Oversized artifact")
                                progress(int(100 * (done + file.tell()) / total))
                        if not valid(tmp, f):
                            raise ValueError("Checksum mismatch")
                        tmp.replace(path)
                        break
                    except (httpx.HTTPError, ValueError):
                        tmp.unlink(missing_ok=True)
                        if attempt == 3:
                            raise ValueError("Download or checksum failed for " + name) from None
                        time.sleep(2**attempt)
            done += f["size"]
            progress(int(100 * done / total))


if __name__ == "__main__":
    keys = sys.argv[1:]
    if not keys:
        defaults = read_defaults()
        keys = [defaults["llm"], defaults["embedding"]]
    for k in keys:
        print("Verifying", k, flush=True)
        download(k)
