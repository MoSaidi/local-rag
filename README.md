# Local RAG Platform

[![CI](https://github.com/MoSaidi/local-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/MoSaidi/local-rag/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![PostgreSQL with pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white)
![llama.cpp](https://img.shields.io/badge/llama.cpp-5B46CC)
![Hugging Face TEI](https://img.shields.io/badge/Hugging%20Face-TEI-FFCC4D?logo=huggingface)
![Docker Compose](https://img.shields.io/badge/Docker%20Compose-1769C2?logo=docker&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-E6522C?logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)

Ask questions about your notes, manuals and research papers. Local RAG runs on one workstation and links answers to the passages it used. It runs on CPU by default, with optional NVIDIA GPU acceleration.

![Local RAG answering a Kubernetes question with links to the source documents](docs/images/chat-with-sources.png)

[Getting started](#getting-started) · [Use your own documents](#use-your-own-documents) · [Commands](#available-commands) · [Documentation](#documentation)

## Features

- Stream answers from Qwen and open numbered citations to inspect or download the source.
- Search the document library by filename, filter by indexing status and retry failed uploads.
- Switch language and embedding models, tune retrieval and check service health in Settings.

## Architecture

![Local RAG architecture with blue arrows for API requests, green for indexing and orange for optional Grafana and Prometheus monitoring](docs/images/global-architecture.png)

[View full-size diagram](docs/images/global-architecture.png) · [Editable Excalidraw file](docs/architecture.excalidraw)

FastAPI serves the React workspace and streams answers from llama.cpp. The ingestion worker and API use the same BGE model to embed document passages and questions. PostgreSQL with pgvector finds related passages for each question.

## Getting started

Use x86-64 Ubuntu or Ubuntu on WSL2 with Docker Compose, Buildx, Go Task and uv. See [installation instructions](docs/development.md#install-prerequisites) for Docker and command-line tools.

Start with four CPU cores, 8 GB of available RAM and 15 GB of free disk, plus space for documents, indexes and backups. Setup needs internet access to download images and models. Chat, search and indexing run locally.

Run these commands from the repository root.

```bash
task setup
task up
```

Open [http://127.0.0.1:8080](http://127.0.0.1:8080) and sign in as **admin** using the initial password in `.local/secrets/admin`. Change it under **Settings → Account**. For authenticated commands, [set RAG_PASSWORD](docs/configuration.md#authenticated-commands).

Keep the service on loopback. This is a single-administrator app. Treat uploaded documents as untrusted input and check cited passages before relying on an answer.

## GPU acceleration

Run `task gpu:check` after setup. If it reports **READY**, run `task gpu:enable`, then select **GPU** under **Settings → Models → Inference device** and save. Check **Settings → System** for the devices in use. See [GPU configuration](docs/configuration.md#nvidia-gpu) for compatibility and CPU fallback.

## Use your own documents

Drop searchable PDFs, DOCX files, UTF-8 Markdown or plain text into **Documents**. Scanned PDFs need OCR first. Once a file shows **Indexed**, ask a question in **Chat**.

To import a folder, run these commands from the project root with the app running. Replace the path with your own.

```bash
task corpus SOURCE="$HOME/Documents/Project Notes"
task ingest SOURCE="$HOME/Documents/Project Notes"
```

`task corpus` lists matching files without uploading them. `task ingest` imports files from the folder and its subfolders, skipping hidden entries and symbolic links. Both commands default to `corpus/input/` if you omit `SOURCE`. You can create that folder for local documents. Git and Docker ignore it.

Imports add to the library and skip identical files. To replace a collection, delete the old files in **Documents**. Changing the source folder or re-indexing leaves previously uploaded files in place.

The screenshots use an optional Kubernetes sample. Run `task ingest:sample` to import 25 pages with source and license information.

| Start a chat | Manage documents |
| --- | --- |
| [![New chat with suggested questions and the indexed document count](docs/images/chat.png)](docs/images/chat.png) | [![Document uploads, search and indexing status](docs/images/documents.png)](docs/images/documents.png) |

| Choose a language model and inference device | Configure embeddings and retrieval |
| --- | --- |
| [![Language models, generation preferences and GPU selection](docs/images/settings-models.png)](docs/images/settings-models.png) | [![Embedding models, retrieval thresholds and context budget](docs/images/settings-retrieval.png)](docs/images/settings-retrieval.png) |
| **Set chunk sizes and upload limits** | **Check service health and active devices** |
| [![Ingestion settings for chunking, overlap and accepted file formats](docs/images/settings-ingestion.png)](docs/images/settings-ingestion.png) | [![System status showing service health, active devices and resource usage](docs/images/settings-system.png)](docs/images/settings-system.png) |

## Optional monitoring

Run `task monitoring:up` after `task up`. Open [Grafana](http://127.0.0.1:3000) as **admin** with the initial password in `.local/secrets/grafana`. The [monitoring guide](docs/monitoring.md) explains the inference, retrieval and indexing panels.

[![Grafana overview and LLM inference metrics](docs/images/monitoring1.png)](docs/images/monitoring1.png)

| Retrieval and grounding | Documents and indexing |
| --- | --- |
| [![Answer mix, similarity and retrieval latency](docs/images/monitoring2.png)](docs/images/monitoring2.png) | [![Worker health, indexing jobs and document storage](docs/images/monitoring3.png)](docs/images/monitoring3.png) |

## Available commands

Run `task --list-all` for the complete list.

| Command | Purpose |
| --- | --- |
| `task check` | Check prerequisites without installing the app |
| `task build` | Build and load the local images with [Buildx Bake](docs/development.md#docker-builds) |
| `task up` / `task down` | Start or stop services while preserving data |
| `task status` / `task logs` | Inspect containers or follow logs |
| `task reindex` | Rebuild the index for existing documents |
| `task backup` | Save the database, documents and recovery credentials |
| `task smoke-test` | Test the running app with temporary data |

## Documentation

- [Architecture and data flow](docs/architecture.md)
- [Configuration and models](docs/configuration.md)
- [HTTP API](docs/api.md)
- [Development, testing and releases](docs/development.md)
- [Backup and recovery](docs/backup-and-recovery.md)
- [Troubleshooting](docs/troubleshooting.md)

## License

[Apache License 2.0](LICENSE)
