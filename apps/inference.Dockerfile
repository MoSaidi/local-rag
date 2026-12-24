ARG IMAGE
FROM local-rag-runtime:1 AS runtime
FROM ${IMAGE}
COPY --from=runtime /opt/python /opt/python
COPY apps/supervisor.py models/catalog.json scripts/gpu_check.py /
USER 1000:1000
ENV HOME=/tmp HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
ENTRYPOINT ["/opt/python/cpython-3.13.15-linux-x86_64-gnu/bin/python3","/supervisor.py"]
CMD []
