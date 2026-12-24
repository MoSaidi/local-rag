import os
import secrets
import subprocess
from pathlib import Path

from archive import backup, compose, restore
from smoke import c, login, req, wait

assert os.environ["COMPOSE_PROJECT_NAME"].startswith("rag-verify-")
login()
key = req("POST", "documents", files={"files": ("restore.txt", "this file must survive restore")})[
    0
]["id"]
wait(lambda: req("GET", "documents/" + key), lambda r: r["status"] == "indexed")
compose("stop", "rag-api", "ingest-worker")
folder = backup()
compose("start", "ingest-worker", "rag-api")
subprocess.run(["bash", "scripts/ready.sh"], check=True)
req("DELETE", "documents/" + key)
wait(lambda: c.get("/api/documents/" + key), lambda r: r.status_code == 404)
compose("stop", "rag-api", "ingest-worker")
restore(folder)
compose("start", "ingest-worker", "rag-api")
subprocess.run(["bash", "scripts/ready.sh"], check=True)
login()
assert req("GET", "documents/" + key)["chunks"]
assert c.get("/api/documents/" + key + "/download").text == "this file must survive restore"
print("Backup and restore passed")
current = Path(".local", os.environ["SECRETS_DIR"], "admin").read_text().strip()
replacement = secrets.token_hex(18)
req("POST", "account/password", json={"current": current, "password": replacement})
assert c.get("/api/settings").status_code == 401
req("POST", "session", json={"username": "admin", "password": replacement})
req("POST", "account/password", json={"current": replacement, "password": current})
login()
print("Password changes and session invalidation passed")
