# RHI Mynd — local-first cognitive core in a container.
# Build:  docker build -t rhi-mynd .
# Run:    docker run --rm -v rhi-mynd-data:/data rhi-mynd
#         docker run --rm -v rhi-mynd-data:/data rhi-mynd explain
#         docker run --rm -v rhi-mynd-data:/data rhi-mynd verify
# State (ledger, savepoints, config, inbox/outbox) lives in /data
# via RHI_HOME; mount a volume there or the brain forgets on exit.
FROM python:3.12-slim

WORKDIR /app

# Only what the package build needs (see .dockerignore for the rest).
COPY pyproject.toml README.md LICENSE ./
COPY rhi_mynd ./rhi_mynd

RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 mynd \
    && mkdir -p /data \
    && chown -R mynd:mynd /data /app

ENV RHI_HOME=/data
VOLUME ["/data"]

USER mynd

ENTRYPOINT ["mynd"]
# `status` is the safe non-interactive default: it creates/loads the
# home in /data and prints state + metrics, then exits. Use
# `docker run ... rhi-mynd start` for the guided first run.
CMD ["status"]
