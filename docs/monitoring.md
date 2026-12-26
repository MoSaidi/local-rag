# Monitoring Local RAG

Start the app with [the usual setup](../README.md#getting-started). If you upgraded an existing installation, run `task build` and `task up` once to update the API and mount its scrape token. Then run `task monitoring:up`.

Open [Grafana](http://127.0.0.1:3000) and sign in as **admin** with the initial password from `.local/secrets/grafana`. Grafana stores password changes in its own database. The workspace and Grafana have separate accounts.

Grafana opens **Local RAG · Observability** with six hours of history. Prometheus samples the API every 15 seconds and keeps 15 days of local history. The dashboard refreshes every 15 seconds. Use the time picker to zoom in on a short test.

## Reading the dashboard

The language and embedding model filters apply to inference and retrieval. Document and worker panels cover the whole workspace. Metrics contain aggregate measurements and model identifiers. Questions, answers, filenames, document IDs and hardware metrics are excluded.

API counters, averages and overview percentiles reset when the API restarts. Rolling percentiles need traffic and at least two scrapes.

### Overview and LLM inference

Compare time to first token with retrieval time to see where a response spends its first few seconds. Inference timing starts after retrieval and prompt assembly. Generation speed includes prompt processing.

The overview divides successful output tokens by total stream time, including interrupted streams. The last generation speed uses the latest successful stream with token usage.

![Grafana overview showing request and token counts, indexed documents and chunks, P95 latency, stream outcomes and generation speed](images/monitoring1.png)

### Retrieval and grounding

The answer mix shows how often the model received document references. Check citations to judge accuracy. Similarity uses the best candidate before filtering. Even eligible chunks can exceed the prompt budget.

![Grafana showing answer modes, best-match similarity, unmatched queries, embedding and vector search latency, and reference tokens](images/monitoring2.png)

### Documents and indexing

Check the worker heartbeat and queue when uploads take longer than expected. Job counts include retained indexing attempts, so reindexing can produce more successful jobs than documents. A document being reindexed can still have a searchable previous revision.

![Grafana showing worker health, indexing jobs and duration, document status, file formats, and storage growth](images/monitoring3.png)

## Operations

| Command | Effect |
| --- | --- |
| `task monitoring:up` | Start both services and provision the dashboard and data source |
| `task monitoring:status` | Show container health |
| `task monitoring:logs` | Follow both services' logs |
| `task monitoring:restart` | Restart running monitoring services |
| `task monitoring:down` | Remove only the monitoring containers and keep their data |

`task down` stops the entire stack. After `task up`, run `task monitoring:up` again to resume collection. Monitoring data lives in `.local/monitoring` and is excluded from application backups. Edit the [dashboard JSON](../monitoring/grafana/dashboards/local-rag.json) in Git to make lasting changes.

Both ports bind to loopback. Prometheus has no interactive login. Keep it local. To change ports, export `GRAFANA_PORT` or `PROMETHEUS_PORT` before startup. Prometheus uses `.local/secrets/metrics` to read only `GET /metrics`.

If panels stay empty, check the [Prometheus targets](http://127.0.0.1:9090/targets) for a healthy `local-rag` scrape. Run `task smoke-test` to upload a temporary document and generate a grounded answer. The smoke test removes its test document and conversation afterward.
