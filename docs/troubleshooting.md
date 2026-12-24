# Troubleshooting

Start with `task status`, `task logs` and `curl -i http://127.0.0.1:8080/readyz`. For shorter logs run `scripts/compose logs --tail 60 rag-api ingest-worker`. Look up the request ID in API logs or the operation ID in worker logs. Never paste raw credentials into an issue.

## Setup and startup

- If Docker cannot connect, start Docker Desktop, enable integration for the active WSL distribution and reopen the Ubuntu shell. On Linux check the local Docker context and daemon permissions. Both the Compose plugin and standalone Compose are supported.
- If Task or uv is missing, add the Linux installation directory to PATH. Use a current uv release that provides the pinned Python builds. Keep the project off shared Windows drives when file modes or mounts behave unexpectedly.
- If a registry or model download fails, check DNS, outbound HTTPS, available disk space and your network's certificate configuration. Rerun `task setup`. Validated model files are reused. Never bypass checksum validation.
- If the API port is busy, identify the conflicting local process or export a different PORT in the same shell before starting. Visit the matching 127.0.0.1 URL. Using localhost instead changes the browser origin.
- The storage and migrate services run once per startup. Exit code 0 is expected. A failed migration prevents application startup. Review logs and restore a known backup if necessary. Do not remove the database volume to fix a missing password.
- If PostgreSQL authentication fails after secret loss, recover the original secret files from a trusted backup. Generating new random files does not change roles in an existing database.

## Chat, retrieval and documents

- General answers indicate no passage cleared the score and token limits. Check Documents for indexed chunks. Try a more specific question, increase the retrieval budget or lower thresholds carefully. English BGE performance varies on other languages.
- If an answer times out, increase the inference timeout, reduce output size or reduce concurrent CPU load. A context error means the question, instructions and output need more space.
- If an upload fails validation, inspect encoding, actual document type and byte limits. Export scanned or encrypted PDFs as searchable, unencrypted PDFs. Split large files. Macro-enabled Office documents are unsupported.
- If indexing stops, check worker heartbeat, queued jobs and TEI health. Restart services and inspect job errors before retrying. Old source links can expire when a revision is replaced.
- If model readiness fails, check available memory and CPU, verify the active catalog entry with `task models MODEL=bge-small` or the corresponding key, then restart. Activation failures keep the previous configuration. During a rebuild the API can respond with HTTP 503.
- If sign-in is throttled, wait one minute. After a password change, [update the password used by Task](configuration.md#authenticated-commands).

## Recovery

If a restore fails, follow the [interrupted restore instructions](backup-and-recovery.md#interrupted-restore) before restarting services.
