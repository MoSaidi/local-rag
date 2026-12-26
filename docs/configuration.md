# Configuration

## Service settings

Use environment variables in the shell launching Task. The example values in `.env.example` are Compose defaults. For persistent overrides copy it to `apps/.env` and edit there. Keep credentials in the generated secret files. Do not edit model control files while running.

| Variable | Default | Meaning |
|---|---:|---|
| LLM_CPU | 4 | llama.cpp container CPU limit |
| TEI_CPU | 2 | TEI CPU limit |
| WORKER_CPU | 2 | ingestion CPU limit |
| LLM_MEMORY | 4g | LLM container limit |
| TEI_MEMORY | 2g | embedding container limit |
| WORKER_MEMORY | 2g | worker container limit |
| PORT | 8080 | API host port, export in the shell for Task scripts |
| GRAFANA_PORT | 3000 | Optional Grafana dashboard port |
| PROMETHEUS_PORT | 9090 | Optional Prometheus port |
| TEST_PORT | 18081 | isolated integration project port |

Recreate containers with `task up` after changing resource limits. The model server uses a single chat slot, three generation threads and a maximum context of 4096. CPU limits can throttle these threads.

## Application settings

Edit [config/defaults.toml](../config/defaults.toml) to change the values used on first startup or by **Settings → Restore defaults**. The migration and API containers mount this directory read-only. A reset reads the file again, so editing it requires no image rebuild. Keep all keys in the file and keep secrets separate.

PostgreSQL stores the active settings. Startup preserves existing values. Use the Settings page to change individual values immediately. Restoring defaults replaces all preferences and can trigger model activation or re-indexing. If you change the default model IDs, choose entries from the model catalog and run `task models` before resetting.

| Key | Default | Validation and effect |
|---|---:|---|
| llm | qwen-1.5b | Installed GGUF catalog entry, reload |
| device | cpu | cpu or gpu. gpu requires `task gpu:enable` and a ready CUDA device, reload |
| embedding | bge-small | Installed TEI catalog entry, full rebuild |
| temperature | 0.3 | 0–2, next generation |
| output | 384 | 16–4096 tokens, limited by context |
| context | 4096 | 512–4096, reload |
| prompt | Plain-language accuracy instruction | 1–4000 characters, next prompt |
| timeout | 120 | 10–600 seconds for inference |
| top_k | 5 | 1–30 nearest chunks |
| similarity | 0.60 | Drop individual passages below this score |
| relevance | 0.65 | General answer when the best score is lower |
| budget | 1200 | 0–4000 LLM tokens for references |
| chunk | 300 | 50–480 embedding tokens, rebuild |
| overlap | 40 | 0–200 and below half the chunk size, rebuild |
| batch | 16 | 1–32 chunks per embedding request |
| upload | 2000000 | 1–50000000 bytes per file |
| formats | pdf, docx, md, txt | Nonempty subset |

Both thresholds are between 0 and 1. Output plus reference budget plus 128 must be below context. The API also measures the actual prompt and question. Long questions can require more room. Reset restores all tabs including model defaults. Unsupported values are rejected before changes are queued.

## Authenticated commands

After changing the admin password, commands such as `task ingest` and `task smoke-test` need the current password. The initial password file stays unchanged. In Bash, read the password without saving it in shell history.

```bash
read -rsp 'Current password: ' RAG_PASSWORD
export RAG_PASSWORD
task smoke-test
unset RAG_PASSWORD
```

## Models and resources

`task models` downloads the defaults from [config/defaults.toml](../config/defaults.toml). Install other catalog entries in **Settings → Models** or run `task models MODEL=qwen-0.5b` or `task models MODEL=bge-base`. Activate installed models in Settings. Save one tab at a time and wait for any rebuild to finish before making another change.

### NVIDIA GPU

Run `task gpu:check` after `task build` or `task setup`. It lists visible graphics hardware, queries the NVIDIA driver and runs a disposable, network-disabled Docker container using the existing runtime image. The probe checks NVIDIA CUDA only. Intel and AMD devices may appear in the inventory.

**READY** means at least one GPU passed CUDA initialization and a 1 MiB allocation and write test in Docker. The command reports free and total VRAM. A specific model may require more memory or a different CUDA version. **NOT READY** returns a nonzero exit status and prints diagnostics. Check `nvidia-smi` and Docker GPU access. On WSL2 the host tool may be unavailable even when Docker succeeds.

When the check is ready, run `task gpu:enable`. It repeats the check and records the result in `.local/gpu`, which keeps GPU mode for later `task build` and `task up` runs. It then rebuilds the inference containers with access to NVIDIA GPUs and restarts the platform.

- **Embeddings** use the TEI CUDA build for the detected GPU architecture. See the [GPU detection script](../scripts/gpu_check.py) for the supported devices and driver requirements. Indexing and query embedding then always run on the GPU. Other GPUs keep embeddings on CPU. Vectors match the CPU backends, so no re-index is needed.
- **Chat** uses the matching llama.cpp CUDA build. **Settings → Models → Inference device** offers **GPU** next to **CPU** only while the LLM container passes the same CUDA memory test. Selecting it and saving restarts llama.cpp with every layer offloaded. If the GPU later becomes unavailable, a saved GPU choice runs on CPU.

Settings → System shows the device each service actually uses. `task gpu:disable` returns both services to the CPU-only builds. `GPU=0 task up` ignores the marker for one start.

On CPU, embedding models run through ONNX Runtime. After updating an existing installation run `task setup` or `task models` once, which downloads each embedding model's ONNX export. Raising `TEI_CPU` speeds up CPU indexing roughly in proportion to the cores given.
