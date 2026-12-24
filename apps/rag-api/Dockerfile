FROM local-rag-runtime:1 AS service
COPY apps/rag-api/pyproject.toml apps/rag-api/uv.lock apps/rag-api/.python-version ./
RUN uv python install && uv sync --locked --no-dev
COPY models /srv/models
COPY apps/core.py .
COPY apps/rag-api/src src
ENV MODELS=/models HOME=/tmp
USER 1000:1000
COPY apps/migrations migrations
CMD ["uv","run","--no-sync","uvicorn","api:app","--host","0.0.0.0","--port","8080","--no-access-log"]
FROM node:26.0.0-bookworm-slim@sha256:3529ef69feecddd94e9c5ecd3d25a96f2f23ea40661f494f932ae2b12ab1977c AS ui
WORKDIR /ui
COPY apps/rag-api/frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY apps/rag-api/frontend .
RUN npm run build
FROM service
COPY --from=ui /ui/dist dist
