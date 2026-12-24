import hashlib
import json
import os
import secrets
import time
from pathlib import Path

import httpx
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from models.manager import catalog


def log(event, **fields):
    print(json.dumps(dict(event=event, time=time.time(), **fields), default=str), flush=True)


def secret(key):
    return Path("/run/secrets", key).read_text().strip()


def db(role=None):
    role = role or os.environ["ROLE"]
    return psycopg.connect(
        host="pgvector",
        dbname="localrag",
        user=role,
        password=secret(role),
        row_factory=dict_row,
        connect_timeout=4,
    )


def one(c, q, *args):
    return c.execute(q, args).fetchone()


def password(s, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + "$"
        + hashlib.scrypt(s.encode(), salt=salt.encode(), n=32768, r=8, p=1, maxmem=67108864).hex()
    )


def config(c):
    return one(c, "select * from settings")["config"]


class Storage:
    def __init__(self, path="/documents"):
        self.path = Path(path)

    def file(self, key):
        from uuid import UUID

        return self.path / str(UUID(str(key)))

    def delete(self, key):
        self.file(key).unlink(missing_ok=True)

    def save(self, key, tmp):
        tmp.replace(self.file(key))


store = Storage()


def enqueue(c, d):
    c.execute("delete from jobs where document=%s and status in ('pending','processing')", (d,))
    row = one(
        c,
        "update documents set generation=generation+1,status='pending',progress=0,error=null where id=%s and status!='deleting' returning generation",
        d,
    )
    if row:
        c.execute(
            "insert into jobs(kind,document,generation) values('index',%s,%s)",
            (d, row["generation"]),
        )


def new_index(c, key, status):
    m = catalog[key]
    return one(
        c,
        "insert into indexes(model,revision,dim,status) values(%s,%s,%s,%s) returning id",
        key,
        m["revision"],
        m["dim"],
        status,
    )["id"]


def migrate():
    from psycopg import sql

    with db("postgres") as c:
        c.execute("select pg_advisory_xact_lock(9042)")
        c.execute("create table if not exists migrations(name text primary key)")
        for role in ["rag", "worker"]:
            if not one(c, "select 1 from pg_roles where rolname=%s", role):
                c.execute(
                    sql.SQL("create role {} login password {}").format(
                        sql.Identifier(role), sql.Literal(secret(role))
                    )
                )
        for p in sorted(Path("migrations").glob("*.sql")):
            if not one(c, "select 1 from migrations where name=%s", p.name):
                c.execute(p.read_text())
                c.execute("insert into migrations values(%s)", (p.name,))
        if not one(c, "select 1 from settings"):
            from settings_config import load_defaults

            defaults = load_defaults()
            c.execute("insert into settings(config) values(%s)", (Jsonb(defaults),))
            new_index(c, defaults["embedding"], "active")
            c.execute("insert into users values('admin',%s,true,0)", (password(secret("admin")),))


if __name__ == "__main__":
    migrate()


def server(kind):
    host = "embeddings" if kind == "embedding" else "llm"
    try:
        return httpx.get("http://" + host + ":8090", timeout=2).json()
    except Exception:
        return {"ready": False}


def embed(texts, key):
    import math

    r = httpx.post(
        "http://embeddings:8080/embed", json={"inputs": texts, "truncate": True}, timeout=90
    )
    r.raise_for_status()
    data = r.json()
    if len(data) != len(texts) or any(
        len(x) != catalog[key]["dim"] or not all(map(math.isfinite, x)) for x in data
    ):
        raise ValueError("Embedding dimension or value mismatch")
    return data
