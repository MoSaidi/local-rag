# Backup and recovery

## Storage

| Location | Contents |
|---|---|
| Compose volumes database and documents | PostgreSQL data and UUID-named original files |
| `.local/models` | Model artifacts, mounted read-only by both inference services and API |
| `.local/control` | Worker-written desired model state |
| `.local/secrets` | Database credentials, session key and initial account password |
| `backups/<timestamp>` | Database dump, originals, model selection, recovery credentials and checksums |

Keep `.local/` and `backups/` private. Anyone with host or Docker privileges may be able to read the data.

## Back up a running installation

Run `task backup` from the project root. It temporarily stops the API and ingestion worker, writes and verifies the archive, then restarts both services.

Copy the entire dated directory to protected storage. **Backups include plaintext documents, chats and credentials.** Encrypt external copies. The archive records the selected models. Their weights can be downloaded again. Test a restore before relying on a backup.

## Restore

**Restoring replaces the current database and uploaded documents.** Only use trusted archives. Checksums detect accidental corruption but cannot establish who created an archive.

1. Start the target installation with `task up`.
2. Substitute the actual backup directory in `task restore BACKUP=backups/YYYYMMDD-HHMMSS` and confirm replacement.
3. Record the safety backup path printed by the script. It verifies the archive, database dump, file paths and model selection before creating that backup and replacing data.
4. Sign in with the account password from the time of the backup. The target keeps its database credentials. Existing sessions expire.
5. Check document downloads, indexed counts and chat before discarding any backup.

## Interrupted restore

A failed restore can leave the API and worker stopped. Inspect the command output before restarting. If replacement never started, run `task up`. If replacement began, run `task restore` with `BACKUP` set to the safety backup path printed before replacement.

## Remove local data

Use `task down` to stop services and keep data. **`task clean` deletes the database and document volumes, model cache, control files, monitoring history, Grafana database and local secrets after confirmation.** Backups, source documents and downloaded sample files remain on disk.
