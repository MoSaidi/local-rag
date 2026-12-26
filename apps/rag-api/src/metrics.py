"""Application measurements only. Never label series with request or document data."""

import hmac
from functools import lru_cache

from core import config, db, one, secret
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest

registry = CollectorRegistry()
labels = ("model", "embedding")
durations = (*Histogram.DEFAULT_BUCKETS[:-1], 20, 30, 60, 90, 120, 180, 300, 600)
token_counts = (0, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096)


def scrape_allowed(request):
    if request.method != "GET" or request.url.path != "/metrics":
        return False
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        return False
    try:
        token = secret("metrics")
    except FileNotFoundError:
        return False
    return bool(token) and hmac.compare_digest(header[7:].encode(), token.encode())


def histogram(name, description, buckets=Histogram.DEFAULT_BUCKETS):
    return Histogram(name, description, labels, buckets=buckets, registry=registry)


requests = Counter("inference_requests", "Generation requests", labels, registry=registry)
tokens = Counter("generated_tokens", "Reported completion tokens", labels, registry=registry)
active = Gauge("inference_active_requests", "Running generations", labels, registry=registry)
speed = Gauge(
    "inference_tokens_per_second",
    "Last successful generation including prompt time",
    labels,
    registry=registry,
)
responses = Counter(
    "inference_responses", "Finished streams", (*labels, "status"), registry=registry
)
answers = Counter(
    "rag_answers", "Completed answers by context mode", (*labels, "mode"), registry=registry
)
empty = Counter(
    "rag_empty_retrievals", "Queries without eligible passages", labels, registry=registry
)
latency = histogram("inference_seconds", "Stream duration for all outcomes", durations)
first = histogram("first_token_seconds", "Stream start to first text", durations)
length = histogram(
    "inference_response_tokens", "Reported tokens per successful response", token_counts
)
retrieval = histogram("retrieval_seconds", "Query embedding and passage retrieval")
embedding = histogram("rag_embedding_seconds", "Query embedding time")
search = histogram("rag_vector_search_seconds", "Passage search in PostgreSQL")
similarity = histogram(
    "rag_similarity_score",
    "Best candidate cosine similarity before filtering",
    (-1, 0, 0.25, 0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1),
)
chunks = histogram(
    "rag_retrieved_chunks",
    "Eligible passages before prompt budgeting",
    (0, 1, 2, 3, 5, 10, 15, 20, 30),
)
context = histogram(
    "rag_context_tokens", "Tokens in references included in the prompt", token_counts
)


@lru_cache
def initialize(model, embedding_model):
    # Establish zero baselines before the first request for a model pair.
    pair = model, embedding_model
    for metric in (
        requests,
        tokens,
        active,
        speed,
        empty,
        latency,
        first,
        length,
        retrieval,
        embedding,
        search,
        similarity,
        chunks,
        context,
    ):
        metric.labels(*pair)
    for status in ("success", "failed", "cancelled"):
        responses.labels(*pair, status)
    for mode in ("documentation", "general"):
        answers.labels(*pair, mode)


def finish(pair, status, mode, elapsed, generated):
    active.labels(*pair).dec()
    latency.labels(*pair).observe(elapsed)
    result = {"done": "success", "failed": "failed", "stopped": "cancelled"}[status]
    responses.labels(*pair, result).inc()
    if generated is not None:
        tokens.labels(*pair).inc(generated)
    if status == "done":
        answers.labels(*pair, mode).inc()
        if generated is not None:
            length.labels(*pair).observe(generated)
            speed.labels(*pair).set(generated / elapsed if elapsed else 0)


def measures(c):
    return one(
        c,
        """select pg_database_size(current_database()) as database_bytes,
        (select coalesce(sum(size),0)::bigint from documents) as document_bytes,
        (select count(*) from documents where indexed is not null and status!='deleting') as indexed_documents,
        (select count(*) from chunks ch join revisions r on ch.revision=r.id join indexes i on i.id=r.idx where i.status='active') as indexed_chunks,
        (select count(*) from jobs where status='pending') as pending_jobs,
        (select count(*) from jobs where status='done' and kind='index') as ingestion_success,
        (select count(*) from jobs where status='failed' and kind='index') as ingestion_failure,
        (select coalesce(sum(duration),0) from jobs where kind='index') as ingestion_seconds,
        (select count(*) from jobs where kind='index' and status='processing') as active_jobs,
        (select avg(duration) from jobs where kind='index' and status='done') as average_index_seconds,
        exists(select 1 from heartbeat where seen>now()-interval '25 seconds') as worker""",
    )


def render():
    with db() as c:
        cfg = config(c)
        initialize(cfg["llm"], cfg["embedding"])
        values = measures(c)
        rows = c.execute(
            "select status, format, count(*) as n from documents group by status, format"
        ).fetchall()
    # Construct a fresh snapshot so concurrent scrapes cannot retain stale labels.
    snapshot = CollectorRegistry()
    for name, value in values.items():
        if value is not None:
            Gauge("local_rag_" + name, name.replace("_", " "), registry=snapshot).set(value)
    for field, choices in (
        ("status", ("pending", "processing", "indexed", "failed", "deleting")),
        ("format", ("pdf", "docx", "md", "txt")),
    ):
        metric = Gauge(
            "local_rag_documents_by_" + field, "Documents by " + field, [field], registry=snapshot
        )
        for choice in choices:
            metric.labels(choice).set(sum(row["n"] for row in rows if row[field] == choice))
    return generate_latest(registry) + generate_latest(snapshot)
