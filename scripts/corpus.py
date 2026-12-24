import argparse
import hashlib
import json
from pathlib import Path

import httpx

from scripts.smoke import login, req

out = Path("corpus/build")


def build_sample():
    out.mkdir(parents=True, exist_ok=True)
    src = (
        httpx.get(
            "https://raw.githubusercontent.com/Josephdara/gke-platform/bbfaee92a76fce920b706f0e9704db3495d4c565/corpus/sources.json"
        )
        .raise_for_status()
        .json()["kubernetes"]
    )
    manifest = {}
    for p in src["pages"]:
        url = f"https://raw.githubusercontent.com/kubernetes/website/{src['commit']}/{src['contentRoot']}/{p}"
        name = Path(p).name
        data = httpx.get(url, timeout=30).raise_for_status().content
        content = (src["attribution"] + "\n" + url + "\n\n").encode() + data
        (out / name).write_bytes(content)
        manifest[name] = {"url": url, "sha256": hashlib.sha256(content).hexdigest()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def documents(root):
    if not root.is_dir():
        raise SystemExit(f"Choose a folder with SOURCE or create {root} and add documents.")
    paths = []
    for directory, folders, files in root.walk():
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in files:
            path = directory / name
            if (
                not name.startswith((".", "~$"))
                and path.suffix.lower() in {".pdf", ".docx", ".md", ".txt"}
                and not path.is_symlink()
                and path.is_file()
            ):
                paths.append(path)
    if not paths:
        raise SystemExit(f"No PDF, DOCX, Markdown or TXT files found in {root}.")
    return sorted(paths)


def ingest(paths, manifest=None):
    login()
    config = req("GET", "settings")["config"]
    failed = 0
    for path in paths:
        try:
            if path.suffix[1:].lower() not in config["formats"]:
                raise ValueError("format disabled in ingestion settings")
            if path.stat().st_size > config["upload"]:
                raise ValueError("exceeds upload limit")
            data = path.read_bytes()
            if manifest and hashlib.sha256(data).hexdigest() != manifest[path.name]["sha256"]:
                raise ValueError("sample checksum mismatch")
            result = req("POST", "documents", files={"files": (path.name, data)})[0]
            print(path, "duplicate" if result.get("duplicate") else "queued")
        except (OSError, RuntimeError, ValueError, httpx.HTTPError) as exc:
            print(path, exc)
            failed += 1
    if failed:
        raise SystemExit(f"Could not import {failed} file(s).")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["list", "ingest", "sample", "reindex"])
    parser.add_argument("--source", type=Path, default=Path("corpus/input"))
    args = parser.parse_args()
    if args.command == "reindex":
        login()
        req("POST", "documents/reindex")
    elif args.command == "sample":
        manifest = build_sample()
        ingest([out / name for name in manifest], manifest)
    elif args.command == "list":
        for path in documents(args.source):
            print(path)
    else:
        ingest(documents(args.source))


if __name__ == "__main__":
    main()
