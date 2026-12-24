import json
import signal
import threading
import time
from pathlib import Path

from core import Jsonb, config, db, embed, log, new_index, one, server, store
from parse import extract

from models.manager import download, installed


def control(kind, cfg):
    target = {"key": cfg[kind]}
    if kind == "llm":
        target["context"] = cfg["context"]
        target["device"] = cfg.get("device", "cpu")
    path = Path("/control", kind)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(target))
    tmp.replace(path)
    for _ in range(100):
        s = server(kind)
        if all(s.get(k) == v for k, v in target.items()):
            if s.get("ready"):
                return
            if s.get("failed"):
                raise ValueError(s["failed"])
        time.sleep(1)
    raise RuntimeError(kind + " readiness timed out")


def claim(c):
    return one(
        c,
        """update jobs set status='processing',attempts=attempts+1,token=gen_random_uuid(),lease=now()+interval '60 seconds',error=null
    where id=(select id from jobs where (status='pending' and run_at<=now()) or (status='processing' and lease<now())
    order by (kind='delete') desc,created for update skip locked limit 1) returning *""",
    )


def check(c, j):
    if not one(
        c,
        "select 1 from jobs where id=%s and token=%s and status='processing' for update",
        j["id"],
        j["token"],
    ):
        raise InterruptedError()


def progress(j, p):
    with db() as c:
        check(c, j)
        c.execute("update jobs set progress=%s where id=%s", (p, j["id"]))
        if j["kind"] == "index":
            c.execute(
                "update documents set status='processing',progress=%s where id=%s and generation=%s",
                (p, j["document"], j["generation"]),
            )


def index(j, d, cfg, idx, notify, live):
    parts = extract(store.file(d["id"]), d["format"], cfg)
    vectors = []
    for i in range(0, len(parts), cfg["batch"]):
        vectors.extend(embed([p[2] for p in parts[i : i + cfg["batch"]]], cfg["embedding"]))
        notify(int(95 * len(vectors) / len(parts)))
    with db() as c:
        if not one(
            c,
            "select 1 from documents where id=%s and generation=%s and status!='deleting' for update",
            d["id"],
            d["generation"],
        ):
            return
        check(c, j)
        c.execute("delete from revisions where document=%s and idx=%s", (d["id"], idx))
        rev = one(
            c,
            "insert into revisions(document,idx,generation) values(%s,%s,%s) returning id",
            d["id"],
            idx,
            d["generation"],
        )["id"]
        for n, ((h, page, text), vec) in enumerate(zip(parts, vectors)):
            chunk = one(
                c,
                "insert into chunks(revision,ordinal,heading,page,content) values(%s,%s,%s,%s,%s) returning id",
                rev,
                n,
                h,
                page,
                text,
            )["id"]
            c.execute("insert into embeddings values(%s,%s,%s)", (chunk, idx, json.dumps(vec)))
        if live:
            c.execute(
                "update documents set status='indexed',indexed=now(),progress=100,error=null where id=%s",
                (d["id"],),
            )


def activate(j, old):
    cfg = j["payload"]
    changed = [
        k
        for k in ["llm", "embedding"]
        if cfg[k] != old[k]
        or (
            k == "llm"
            and (
                cfg["context"] != old["context"]
                or cfg.get("device", "cpu") != old.get("device", "cpu")
            )
        )
    ]
    rebuild = any(old[k] != cfg[k] for k in ("embedding", "chunk", "overlap"))
    with db() as c:
        c.execute("update settings set maintenance=true")
        c.execute("delete from indexes where status='building'")
    try:
        for k in changed:
            if not installed(cfg[k], True):
                raise ValueError("Invalid model files")
            control(k, cfg)
        progress(j, 5)
        if rebuild:
            embed(["readiness probe"], cfg["embedding"])
            with db() as c:
                idx = new_index(c, cfg["embedding"], "building")
                docs = c.execute(
                    "select * from documents where indexed is not null and status!='deleting'"
                ).fetchall()
            for n, d in enumerate(docs):
                index(
                    j,
                    d,
                    cfg,
                    idx,
                    lambda p: progress(j, 5 + int((100 * n + p) * 0.9 / len(docs))),
                    False,
                )
        with db() as c:
            check(c, j)
            if rebuild:
                if one(
                    c,
                    "select 1 from documents d where indexed is not null and status!='deleting' and not exists(select 1 from revisions r where r.document=d.id and r.idx=%s and r.generation=d.generation)",
                    idx,
                ):
                    raise ValueError("Documents changed during indexing")
                c.execute("update indexes set status='retired' where status='active'")
                c.execute("update indexes set status='active' where id=%s", (idx,))
                c.execute(
                    "update documents set indexed=now() where indexed is not null and status!='deleting'"
                )
                c.execute("delete from indexes where status='retired'")
            c.execute(
                "update settings set config=%s,maintenance=false,version=version+1", (Jsonb(cfg),)
            )
    except BaseException:
        for k in changed:
            control(k, old)
        with db() as c:
            c.execute("delete from indexes where status='building'")
            c.execute("update settings set maintenance=false")
        raise


def process(j):
    kind = j["kind"]
    with db() as c:
        cfg = config(c)
        if j["document"]:
            d = one(c, "select * from documents where id=%s", j["document"])
        idx = one(c, "select id from indexes where status='active'")["id"]
    if kind == "delete":
        if d["status"] != "deleting":
            raise InterruptedError()
        store.delete(d["id"])
        with db() as c:
            c.execute("delete from documents where id=%s and status='deleting'", (d["id"],))
    elif kind == "install":
        last = -1

        def report(n):
            nonlocal last
            if last != n:
                progress(j, n)
                last = n

        download(j["payload"]["key"], report)
    elif kind == "activate":
        activate(j, cfg)
    else:
        progress(j, 1)
        index(j, d, cfg, idx, lambda p: progress(j, p), True)


active = None


def heartbeat():
    while True:
        try:
            with db() as c:
                c.execute(
                    "insert into heartbeat(seen) values(now()) on conflict(id) do update set seen=now()"
                )
                if active:
                    c.execute(
                        "update jobs set lease=now()+interval '60 seconds' where token=%s and status='processing'",
                        (active,),
                    )
            Path("/tmp/alive").touch()
        except Exception:
            log("heartbeat_failed")
        time.sleep(5)


def run(j):
    global active
    active = j["token"]
    start = time.monotonic()
    log("started", job=j["id"], kind=j["kind"])
    try:
        process(j)
        with db() as c:
            c.execute(
                "update jobs set status='done',progress=100,duration=%s where token=%s",
                (time.monotonic() - start, active),
            )
        log("completed", job=j["id"])
    except InterruptedError:
        log("cancelled", job=j["id"])
    except Exception as ex:
        retry = j["kind"] == "delete" or (
            j["attempts"] < 3 and j["kind"] != "activate" and not isinstance(ex, ValueError)
        )
        error = (
            str(ex)[:160]
            if isinstance(ex, (ValueError, RuntimeError, TimeoutError))
            else type(ex).__name__
        )
        log("failed", job=j["id"], error=error, retry=retry)
        status = "pending" if retry else "failed"
        with db() as c:
            c.execute(
                "update jobs set status=%s,error=%s,run_at=now()+%s*interval '1 second',duration=%s where token=%s",
                (status, error, 2 ** min(j["attempts"], 8), time.monotonic() - start, active),
            )
            if j["kind"] == "index":
                c.execute(
                    "update documents set status=%s,error=%s where id=%s and generation=%s",
                    (status, error, j["document"], j["generation"]),
                )
    finally:
        active = None


def main():
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    with db() as lock:
        lock.autocommit = True
        if not one(lock, "select pg_try_advisory_lock(1286) as ok")["ok"]:
            return
        threading.Thread(target=heartbeat, daemon=True).start()
        cfg = config(lock)
        for k in ["llm", "embedding"]:
            control(k, cfg)
        with db() as c:
            c.execute("update jobs set lease=now() where status='processing'")
            c.execute("delete from indexes where status='building'")
            c.execute("update settings set maintenance=false")
        while not stop.is_set():
            lock.execute("select 1")
            with db() as c:
                j = claim(c)
            if j:
                run(j)
            else:
                stop.wait(1)


if __name__ == "__main__":
    main()
