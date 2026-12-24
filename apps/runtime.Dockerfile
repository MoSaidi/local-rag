FROM ghcr.io/astral-sh/uv:0.12.17@sha256:10787c682e4184e4f290de1171fd4703dc63de99221f10fe1c99002ce7fa9acc AS uv
FROM debian:bookworm-slim@sha256:8fc23199a66929a35c183c2592c022cd5a99f07fd512fc0e1b9cee4b7329fe2c
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_INSTALL_DIR=/opt/python UV_NO_CACHE=1 UV_MANAGED_PYTHON=1 UV_LINK_MODE=copy PYTHONPATH=/srv:/srv/src PYTHONUNBUFFERED=1 UV_FROZEN=1 UV_NO_SYNC=1
WORKDIR /srv
COPY apps/ingest/.python-version .
# Keep the link inside the tree copied into the inference images.
ENV PATH="/opt/python/bin:${PATH}"
RUN uv python install \
    && mkdir -p /opt/python/bin \
    && ln -s "$(uv python find --managed-python)" /opt/python/bin/python-runtime \
    && python-runtime --version
