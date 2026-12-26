"""Offline writers, logical PostgreSQL dump and matching originals."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from uuid import UUID


def compose(*args, **kwargs):
    return subprocess.run(["scripts/compose", *args], check=True, **kwargs)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    if set(manifest) != {"db.dump", "originals.tar", "models.json", "recovery.tar"}:
        raise ValueError("Unexpected backup contents")
    for name, expected in manifest.items():
        if digest(folder / name) != expected:
            raise ValueError("Backup verification failed: " + name)
    with tarfile.open(folder / "originals.tar") as t:
        for item in t:
            if item.name == "." and item.isdir():
                continue
            if not item.isfile() or item.name not in (
                "./" + str(UUID(Path(item.name).name)),
                str(UUID(Path(item.name).name)),
            ):
                raise ValueError("Invalid entry")
    with (folder / "db.dump").open("rb") as f:
        compose(
            "exec", "-T", "pgvector", "pg_restore", "--list", stdin=f, stdout=subprocess.DEVNULL
        )


pg = ["exec", "-T", "pgvector"]
files = ["run", "--rm", "--no-deps", "-T", "rag-api"]


def backup():
    folder = Path("backups") / time.strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, mode=0o700)
    with (folder / "db.dump").open("wb") as f:
        compose(*pg, "pg_dump", "-U", "postgres", "-Fc", "localrag", stdout=f)
    with (folder / "originals.tar").open("wb") as f:
        compose(*files, "tar", "-C", "/documents", "--exclude=.upload-*", "-cf", "-", ".", stdout=f)
    with tarfile.open(folder / "recovery.tar", "w") as t:
        t.add(Path(".local", os.getenv("SECRETS_DIR", "secrets")), arcname="secrets")
    raw = compose(
        *pg,
        "psql",
        "-U",
        "postgres",
        "localrag",
        "-Atc",
        "select config from settings",
        capture_output=True,
    )
    cfg = json.loads(raw.stdout)
    (folder / "models.json").write_text(json.dumps([cfg["llm"], cfg["embedding"]]))
    (folder / "manifest.json").write_text(json.dumps({p.name: digest(p) for p in folder.iterdir()}))
    validate(folder)
    print(folder, flush=True)
    return folder


def restore(folder):
    validate(folder)
    keys = json.loads((folder / "models.json").read_text())
    catalog = json.loads(Path("models/catalog.json").read_text())
    if len(keys) != 2 or any(k not in catalog for k in keys):
        raise ValueError("Unsupported models")
    subprocess.run(
        ["uv", "run", "--locked", "--project", "apps/ingest", "models/manager.py", *keys],
        check=True,
    )
    print("Safety backup before restoring", flush=True)
    backup()
    with (folder / "db.dump").open("rb") as f:
        compose(
            *pg,
            "pg_restore",
            "-U",
            "postgres",
            "-d",
            "localrag",
            "--clean",
            "--if-exists",
            "--single-transaction",
            stdin=f,
        )
    compose(*files, "find", "/documents", "-type", "f", "-delete")
    with (folder / "originals.tar").open("rb") as f:
        compose(
            *files,
            "tar",
            "-C",
            "/documents",
            "--no-same-owner",
            "--no-same-permissions",
            "-xf",
            "-",
            stdin=f,
        )
    compose(*pg, "psql", "-U", "postgres", "localrag", "-c", "update users set epoch=epoch+1")
    compose("run", "--rm", "--no-deps", "-T", "migrate")


def main():
    os.umask(0o077)
    if sys.argv[1] == "clean":
        for name in ("models", "control", "secrets", "monitoring"):
            p = Path(".local", name)
            if p.exists():
                shutil.rmtree(p)
        return
    compose("stop", "rag-api", "ingest-worker")
    if sys.argv[1] == "backup":
        try:
            backup()
        finally:
            compose("start", "ingest-worker", "rag-api")
    elif sys.argv[1] == "restore":
        restore(Path(sys.argv[2]))
        compose("start", "ingest-worker", "rag-api")


if __name__ == "__main__":
    main()
