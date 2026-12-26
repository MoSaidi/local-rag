# Local HTTP API

The base origin is `http://127.0.0.1:8080`. All API requests except login require the signed assistant_session cookie. Sessions last eight hours. Supply the exact Origin and X-Local-RAG header with value 1 for every mutation including login. JSON is the default body format. File uploads use multipart form data. The browser client implements these contracts in the frontend source. An authenticated Python example follows.

```python
import getpass
import httpx

origin = "http://127.0.0.1:8080"
with httpx.Client(base_url=origin, headers={"Origin": origin, "X-Local-RAG": "1"}) as client:
    client.post("/api/session", json={"username": "admin", "password": getpass.getpass()}).raise_for_status()
    print(client.get("/api/documents").raise_for_status().json())
```

| Method and path | Body or response |
|---|---|
| GET /healthz, GET /readyz | Process and aggregate readiness, public |
| GET /metrics | Prometheus text for administrators or the dedicated [scrape token](monitoring.md) sent as a Bearer token |
| POST /api/session | username and password, sets HttpOnly cookie |
| GET /api/session, DELETE /api/session | Account summary or invalidate sessions |
| POST /api/account/password | current and password, at least 12 new characters, invalidates sessions |
| POST /api/chat | message and optional conversation_id, returns event stream |
| GET /api/conversations | List owned threads by update time |
| GET /api/conversations/{id} | Thread and persisted messages |
| PATCH /api/conversations/{id}, DELETE /api/conversations/{id} | Set title or remove thread |
| GET /api/sources/{id} | Source chunk, filename, heading and page |
| POST /api/documents | Repeated files field, returns IDs and duplicate indicators |
| GET /api/documents, GET /api/documents/{id} | Metadata, counts, progress and error |
| GET /api/documents/{id}/download | Original file attachment |
| DELETE /api/documents/{id} | Mark deleting and enqueue cleanup |
| POST /api/documents/{id}/retry, POST /api/documents/{id}/reindex | Enqueue an individual revision |
| POST /api/documents/reindex | Queue all eligible documents |
| GET /api/settings, PATCH /api/settings | Active configuration and version, or update a subset of configuration keys |
| POST /api/settings/reset | Restore defaults |
| GET /api/models | Catalog, installed state, bytes, revisions and dimensions |
| POST /api/models/install, POST /api/models/activate | JSON key field resolves to an allowlisted entry |
| GET /api/operations, GET /api/operations/{id} | Operation state, progress, attempts and errors |
| GET /api/system/status, GET /api/status | Service health, active revisions, sizes and measured resources |

A settings mutation returns done or a pending job ID. Poll operations until done or failed. Re-read settings for the committed values. Document operations use the document status for progress. Administrator checks cover configuration changes, model installation, activation, operations, deletion and re-indexing.

Chat streams SSE with JSON data. The meta event contains conversation_id, mode and sources in numeric reference order. Token events append text. The done event provides the final citation-validated content. Error events describe interruption. Cancel the HTTP request to stop generation. The documentation mode indicates passages were supplied, without guaranteeing every answer claim is supported.

Expect HTTP 400 or 422 for invalid inputs, 401 for expired credentials, 403 for origin or permission failures, 404 for missing resources, 409 for concurrent changes, 413 for size limits, 429 for throttling and 503 for unavailable services. Use the X-Request-ID response header to correlate logs.
