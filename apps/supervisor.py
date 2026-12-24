import hashlib
import json
import os
import signal
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import urlopen

kind = os.environ["KIND"]
catalog = json.loads(Path("/catalog.json").read_text())
state = {"ready": False}


def detect_gpu():
    """Return the first CUDA device that passes the memory test, or None.

    GPU is offered only when the image ships the llama.cpp CUDA backend and
    Docker exposes a working NVIDIA device to this container.
    """
    if kind != "llm" or not any(Path("/app").glob("libggml-cuda*.so*")):
        return None
    try:
        from gpu_check import cuda_devices

        ready = [d for d in cuda_devices() if "error" not in d]
    except Exception:
        return None
    return ready[0] if ready else None


gpu = detect_gpu()


class Status(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({**state, "gpu": gpu}).encode())

    def log_message(self, *args):
        pass


def command(target):
    key = target["key"]
    model = catalog[key]
    if bool(model["dim"]) != (kind == "embedding"):
        raise ValueError("Incompatible model")
    path = Path("/models") / key
    limit = Path("/sys/fs/cgroup/memory.max")
    if not limit.exists():
        limit = Path("/sys/fs/cgroup/memory/memory.limit_in_bytes")
    if (
        limit.exists()
        and limit.read_text().strip() != "max"
        and int(limit.read_text()) < sum(f["size"] for f in model["files"].values()) * 2 + 300000000
    ):
        raise ValueError("Insufficient memory")
    for name, f in model["files"].items():
        file = path / name
        if not file.is_file():
            raise ValueError(f"Missing {key}/{name}. Reinstall the model.")
        with file.open("rb") as stream:
            if (
                file.stat().st_size != f["size"]
                or hashlib.file_digest(stream, "sha256").hexdigest() != f["sha256"]
            ):
                raise ValueError("Invalid model")
    if kind == "embedding":
        return [
            "text-embeddings-router",
            "--model-id",
            str(path),
            "--hostname",
            "0.0.0.0",
            "--port",
            "8080",
            "--json-output",
            "--tokenization-workers",
            "2",
        ]
    n = int(target["context"])
    if not 512 <= n <= 4096:
        raise ValueError("Invalid context")
    # A saved GPU choice falls back to CPU when the GPU is no longer available.
    layers = "999" if target.get("device") == "gpu" and gpu else "0"
    return [
        "/app/llama-server",
        "--model",
        str(path / next(iter(model["files"]))),
        "--host",
        "0.0.0.0",
        "--port",
        "8080",
        "--threads",
        "3",
        "--parallel",
        "1",
        "--ctx-size",
        str(n),
        "--n-gpu-layers",
        layers,
        "--no-webui",
        "--metrics",
        "--alias",
        key,
    ]


def stop(*args):
    if child and child.poll() is None:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
    if args:
        raise SystemExit()


child = None
running = {}
signal.signal(signal.SIGTERM, stop)
threading.Thread(target=HTTPServer(("", 8090), Status).serve_forever, daemon=True).start()
path = Path("/control") / kind
current = None
while True:
    try:
        # The worker publishes the committed database configuration on startup.
        if not path.exists():
            time.sleep(1)
            continue
        target = json.loads(path.read_text())
        if current != target or not child or child.poll() is not None:
            try:
                cmd = command(target)
            except Exception as ex:
                # Report the rejected target so the worker fails fast and rolls back.
                state = {**target, "ready": False, "failed": str(ex)[:160] or type(ex).__name__}
                time.sleep(1)
                continue
            running = {"running_on": os.getenv("ACCELERATOR", "cpu")}
            if kind == "llm":
                running["running_on"] = (
                    "cpu" if cmd[cmd.index("--n-gpu-layers") + 1] == "0" else "gpu"
                )
            state = {**target, **running, "ready": False}
            stop()
            child = subprocess.Popen(cmd)
            current = target
        with urlopen("http://127.0.0.1:8080/health", timeout=2) as res:
            state = {**current, **running, "ready": res.status == 200}
    except Exception as ex:
        state = {**state, "ready": False, "error": type(ex).__name__}
    time.sleep(1)
