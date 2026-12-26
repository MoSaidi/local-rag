import json
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import MagicMock

import api
import metrics
import pytest
from fastapi.testclient import TestClient


def test_scraper_is_read_only(monkeypatch):
    monkeypatch.setattr(metrics, "secret", lambda name: "test-token" if name == "metrics" else "")
    monkeypatch.setattr(metrics, "render", lambda: b"example 1\n")
    client = TestClient(api.app)
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code == 401
    headers = {"Authorization": "Bearer test-token"}
    assert client.get("/metrics", headers=headers).text == "example 1\n"
    assert client.get("/api/documents", headers=headers).status_code == 401
    assert client.head("/metrics", headers=headers).status_code == 401
    monkeypatch.setattr(api, "identify", lambda r: {"admin": False})
    assert client.get("/metrics").status_code == 403
    monkeypatch.setattr(api, "identify", lambda r: {"admin": True})
    assert client.get("/metrics").status_code == 200


@pytest.mark.parametrize(
    "status,result", [("done", "success"), ("failed", "failed"), ("stopped", "cancelled")]
)
def test_stream_outcome(status, result):
    pair = ("test-" + status, "embedding")
    metrics.initialize(*pair)
    metrics.active.labels(*pair).inc()
    metrics.finish(pair, status, "documentation", 2, 12 if status == "done" else None)
    labels = dict(zip(metrics.labels, pair))
    sample = metrics.registry.get_sample_value
    assert sample("inference_active_requests", labels) == 0
    assert sample("inference_responses_total", dict(labels, status=result)) == 1
    assert sample("inference_tokens_per_second", labels) == (6 if status == "done" else 0)
    assert sample("rag_answers_total", dict(labels, mode="documentation")) == int(status == "done")


def test_scrape_and_retrieval(monkeypatch):
    cfg = dict(llm="test-rag", embedding="bge-small", top_k=3, similarity=0.6, relevance=0.65)
    conn = MagicMock()
    for module in (api, metrics):
        monkeypatch.setattr(module, "db", lambda: nullcontext(conn))
    monkeypatch.setattr(api, "server", lambda kind: {"key": cfg["embedding"]})
    monkeypatch.setattr(api, "embed", lambda qs, key: [[0]])
    monkeypatch.setattr(api, "one", lambda *args: {"maintenance": False})
    conn.execute.return_value.fetchall.return_value = [{"score": 0.4}]
    assert api.retrieve("private question", cfg) == []
    labels = {"model": cfg["llm"], "embedding": cfg["embedding"]}
    assert metrics.registry.get_sample_value("rag_empty_retrievals_total", labels) == 1
    assert metrics.registry.get_sample_value("rag_similarity_score_sum", labels) == 0.4
    monkeypatch.setattr(metrics, "config", lambda c: cfg)
    monkeypatch.setattr(
        metrics, "measures", lambda c: {"worker": True, "average_index_seconds": None}
    )
    conn.execute.return_value.fetchall.return_value = [
        {"status": "indexed", "format": "txt", "n": 2}
    ]
    data = metrics.render()
    assert b'local_rag_documents_by_status{status="indexed"} 2.0' in data
    assert b'local_rag_documents_by_format{format="txt"} 2.0' in data
    assert b"private question" not in data and b"process_cpu" not in data
    conn.execute.return_value.fetchall.return_value = []
    assert b'local_rag_documents_by_format{format="txt"} 0.0' in metrics.render()


def test_dashboard_scope_and_filters():
    dashboard = json.loads(
        (
            Path(__file__).resolve().parents[3] / "monitoring/grafana/dashboards/local-rag.json"
        ).read_text()
    )
    panels = dashboard["panels"]
    assert len({p["id"] for p in panels}) == len(panels)
    assert {v["name"] for v in dashboard["templating"]["list"]} == {"model", "embedding"}
    for panel in panels:
        if panel["type"] != "row":
            assert panel["datasource"]["uid"] == "local-rag-prom"
            for target in panel["targets"]:
                assert 'job="local-rag"' in target["expr"]
