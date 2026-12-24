FROM local-rag-runtime:1 AS service
COPY apps/ingest/pyproject.toml apps/ingest/uv.lock apps/ingest/.python-version ./
RUN uv python install && uv sync --locked --no-dev
COPY models /srv/models
COPY apps/core.py .
COPY apps/ingest/src src
ENV MODELS=/models HOME=/tmp
USER 1000:1000
CMD ["uv","run","--no-sync","src/worker.py"]
