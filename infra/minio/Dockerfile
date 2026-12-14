# The community registry image is no longer anonymously available. Build the
# requested MinIO implementation from a pinned official source release instead.
FROM golang:1.24.7-bookworm AS build
ENV CGO_ENABLED=0
RUN go install -ldflags="-s -w" github.com/minio/minio@RELEASE.2025-09-07T16-13-09Z

FROM debian:bookworm-slim
LABEL org.opencontainers.image.source="https://github.com/minio/minio" \
      org.opencontainers.image.version="RELEASE.2025-09-07T16-13-09Z" \
      org.opencontainers.image.licenses="AGPL-3.0-only"
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 minio \
    && mkdir /data && chown minio:minio /data
COPY --from=build /go/bin/minio /usr/local/bin/minio
COPY --from=build /go/pkg/mod/github.com/minio/minio@*/LICENSE /licenses/MINIO-LICENSE
USER minio
EXPOSE 9000 9001
ENTRYPOINT ["minio"]
