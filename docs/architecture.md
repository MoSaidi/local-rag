# Data flow and recovery

## Service boundaries

Compose creates a bridge network for the five long-running services. By default, only the API binds to a host interface. Storage initialization and SQL migration run to completion before application startup. PostgreSQL owns the schema. A migration ledger and an advisory lock serialize numbered SQL scripts. Runtime roles get explicit table grants. The worker has no access to password hashes or conversations.

The API and worker share a UUID-keyed document volume. The storage adapter in `apps/core.py` maps keys to local paths. A future object store would need a staging or streaming implementation for parsing and download. File content never determines a storage path.

## Optional monitoring

The [monitoring profile](monitoring.md) adds two loopback ports. Grafana queries Prometheus on a separate network. Prometheus reads the API’s aggregate measurements over the application network using a dedicated bearer token.

```mermaid
flowchart LR
    Browser -->|127.0.0.1 port 3000| Grafana
    Grafana -->|PromQL| Prometheus
    Prometheus -->|GET /metrics every 15s| API[FastAPI]
    API -->|Document and job counts| PostgreSQL
```

## Chat and retrieval

FastAPI embeds the question with the same model used to index the documents. It ranks passages by cosine similarity, filters them using the [retrieval settings](configuration.md#application-settings) and uses the language model’s tokenizer to fit the selected text into the available context. When no passage qualifies, the UI identifies the answer as general.

The API streams the answer and checks that citation numbers refer to supplied passages. A valid number does not guarantee that the passage supports the claim. Open a source in Chat to check the text, heading or page.

## Upload and indexing

1. The API checks request size, formats, signatures, ZIP metadata and per-file limits. It computes a SHA-256 digest while staging each file. A unique checksum prevents duplicate documents. Multi-file requests commit each file independently. The UI sends one request per file.
2. File publication and job insertion take place before database commit. If a handled error occurs, staging and unpublished originals are cleaned up. A crash between filesystem and database operations can leave orphan files. Inspect the volume against the documents table before manual cleanup.
3. One worker holds a PostgreSQL advisory lock. It claims due jobs with row locking and SKIP LOCKED, renews a 60-second lease, and reclaims interrupted work on restart. Transient indexing failures retry with exponential backoff for up to three attempts. A manual retry supersedes unfinished work.
4. Parsing has a 30-second deadline. The BGE tokenizer supplies token offsets. Sections and PDF pages retain their metadata. TEI embeds batches. The worker checks vector lengths and finite values, then publishes a document revision in one transaction after rechecking the job token and document generation.
5. Delete invalidates jobs, removes revisions and queues physical deletion. Retrieval immediately excludes deleting records. Deletion jobs retry until the file is absent and the metadata is removed. Old answers can retain titles and text. Deleted source links return 404.

## Model transitions

The trusted catalog pins repositories, revisions, artifact lengths and SHA-256 digests. Installation writes temporary files and renames verified artifacts. The worker writes a selected catalog key and context to the control directory. Each inference container runs a fixed-command supervisor with a read-only model cache and control mount. Its internal status listener on port 8090 accepts no control commands. The supervisor checks configured memory limits, file integrity and model compatibility before starting the process.

A configuration operation records the desired settings separately from the active settings. During a change, chat is paused. A new embedding index has its own ID, revision and dimensions. PostgreSQL uses dimension-specific HNSW expression indexes. Queries filter by active index, revision and dimension. The worker rebuilds previously searchable files, checks revision coverage and atomically publishes the new index and settings. On failure it reloads the old model and discards the unfinished index. Pending first-time uploads run against the committed configuration. A restart reconciles model targets with the database before processing work.

## Operational limits

This deployment intentionally runs one API process and one worker. Authentication throttles are in memory. A long model operation can delay new ingestion. Deletion is logically immediate even when filesystem cleanup is delayed. Large rebuilds need space for two sets of vectors. Ordinary model changes pause chat, so finish active answers first. The worker and API write JSON event logs. Third-party servers also emit their native logs.
