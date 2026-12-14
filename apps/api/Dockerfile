FROM python:3.12.12-slim-bookworm AS model
COPY infra/models /model-tools
RUN python /model-tools/download.py --output /opt/waveform-model

FROM mwader/static-ffmpeg:7.1.1@sha256:11a44711684c0b9f754c047dcd64235b8b52deab251bd0e0a86f22faa160749c AS ffmpeg

FROM python:3.12.12-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/apps/api:/app/apps/worker
WORKDIR /app
COPY apps/api/requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install -r /tmp/requirements.txt \
    && useradd --create-home --uid 10001 waveform
COPY apps/api/requirements-ml.txt /tmp/requirements-ml.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install -r /tmp/requirements-ml.txt
COPY --from=model /opt/waveform-model /opt/waveform-model
ENV WAVEFORM_MODEL_DIRECTORY=/opt/waveform-model \
    HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
COPY --chown=waveform:waveform apps/api /app/apps/api
COPY --chown=waveform:waveform apps/worker /app/apps/worker
COPY --chown=waveform:waveform infra/minio /app/infra/minio
USER waveform

# A separate process and image target, not a request-path microservice.
FROM base AS worker
COPY --from=ffmpeg /ffmpeg /usr/local/bin/ffmpeg
COPY --from=ffmpeg /ffprobe /usr/local/bin/ffprobe
CMD ["arq", "waveform_worker.settings.WorkerSettings"]

FROM base AS api
EXPOSE 8000
CMD ["python", "-m", "waveform.bootstrap"]
