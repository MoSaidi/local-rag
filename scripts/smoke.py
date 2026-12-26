import json
import os
import secrets
import time
from pathlib import Path

import httpx
from prometheus_client.parser import text_string_to_metric_families

origin = "http://127.0.0.1:" + os.getenv("PORT", "8080")
c = httpx.Client(base_url=origin, headers={"Origin": origin, "X-Local-RAG": "1"}, timeout=180)


def req(method, url, **kw):
    r = c.request(method, "/api/" + url, **kw)
    if r.is_error:
        raise RuntimeError(f"{url} {r.status_code} {r.text[:120]}")
    return r.json()


def wait(fetch, test, timeout=180):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = fetch()
        if test(v):
            return v
        time.sleep(1)
    raise TimeoutError("Operation timed out")


def login():
    wait(lambda: c.get("/readyz"), lambda r: r.is_success)
    assert c.get("/api/documents").status_code == 401
    req(
        "POST",
        "session",
        json=dict(
            username="admin",
            password=os.getenv("RAG_PASSWORD")
            or Path(".local", os.getenv("SECRETS_DIR", "secrets"), "admin").read_text().strip(),
        ),
    )
    print("Authenticated and ready", flush=True)


def chat(q):
    r = c.post("/api/chat", json={"message": q})
    if r.status_code != 200:
        raise RuntimeError(r.text[:120])
    events = {
        e.splitlines()[0][7:]: json.loads(e.splitlines()[1][6:])
        for e in r.text.strip().split("\n\n")
    }
    assert "done" in events and "token" in events, events.keys()
    return events


def grounded_answers():
    response = c.get("/metrics")
    response.raise_for_status()
    return sum(
        sample.value
        for family in text_string_to_metric_families(response.text)
        for sample in family.samples
        if sample.name == "rag_answers_total" and sample.labels["mode"] == "documentation"
    )


def smoke():
    login()
    assert req("GET", "system/status")["worker"]
    before = grounded_answers()
    q = "The Celadon Observatory launch code is " + secrets.token_hex(6) + "."
    id = req("POST", "documents", files={"files": ("smoke.txt", q)})[0]["id"]
    try:
        d = wait(
            lambda: req("GET", "documents/" + id), lambda d: d["status"] in ("failed", "indexed")
        )
        assert d["chunks"], d["error"]
        assert c.get("/api/documents/" + id + "/download").text == q
        print("Upload, indexing and download passed", flush=True)
        e = chat(q)
        cid = e["meta"]["conversation_id"]
        try:
            assert any(s["document"] == id for s in e["meta"]["sources"])
            assert grounded_answers() > before
            req("PATCH", "conversations/" + cid, json={"title": "Smoke"})
            assert len(req("GET", "conversations/" + cid)["messages"]) == 2
            print("Grounded stream and conversation passed", flush=True)
        finally:
            req("DELETE", "conversations/" + cid)
    finally:
        req("DELETE", "documents/" + id)
        wait(lambda: c.get("/api/documents/" + id), lambda r: r.status_code == 404)


if __name__ == "__main__":
    smoke()
