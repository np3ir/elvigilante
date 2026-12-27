# syntax=docker/dockerfile:1.7
# elvigilante-aio: OrpheusDL + abq (best quality across TIDAL/Qobuz/Deezer/Apple Music)
# with a web page. Build context = repo root.
# Multi-arch: linux/amd64 and linux/arm64 (Apple Silicon Macs, ARM NAS).
# Apple Music works through gamdl 5: this image contains NO Apple software.
FROM python:3.13-slim-trixie AS app
ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
# fdkaac encodes AAC with Fraunhofer's libfdk_aac (Debian contrib / non-free). It is a program
# of its own because an FFmpeg built with that library may not be redistributed.
RUN sed -i 's/^Components: main$/Components: main contrib non-free/' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
      ffmpeg fdkaac curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements-core.txt aio/requirements.txt /tmp/req/
COPY modules/applemusic/requirements.txt /tmp/req/applemusic.txt
RUN python -m venv /app/.venv \
    && /app/.venv/bin/pip install -r /tmp/req/requirements-core.txt -r /tmp/req/requirements.txt -r /tmp/req/applemusic.txt \
    && ln -s /app/.venv/bin/gamdl /usr/local/bin/gamdl \
    && rm -rf /tmp/req
COPY orpheus /app/orpheus
COPY utils /app/utils
COPY platforms /app/platforms
COPY tests /app/tests
COPY *.py pyproject.toml /app/
COPY aio /app/aio
COPY modules/__init__.py /app/modules/__init__.py
COPY modules/qobuz /app/modules/qobuz
COPY modules/deezer /app/modules/deezer
COPY modules/tidal /app/modules/tidal
COPY modules/spotify /app/modules/spotify
COPY modules/applemusic /app/modules/applemusic
COPY --chmod=0755 docker/aio/bin/abq docker/aio/bin/orpheus /usr/local/bin/
COPY docker/aio/make_seed.py docker/aio/settings.house.json /tmp/
# make_seed runs OrpheusDL as root: drop what it leaves (config/, /tmp/orpheus-file-locks)
# or uid 1000 could not take its file locks at run time.
RUN /app/.venv/bin/python /tmp/make_seed.py && rm -rf /app/config && find /tmp -mindepth 1 -delete \
    && ln -s /data/config /app/config && ln -s /data/config/temp /app/temp \
    && mkdir -p /data/config/temp /music /videos /lyrics && chown -R 1000:1000 /data /music /videos /lyrics
USER 1000:1000
ARG VERSION=dev
ENV HOME=/data/config PYTHONPATH=/app AIO_VERSION=$VERSION
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD curl -sf -H 'Host: localhost' http://127.0.0.1:8765/health || exit 1
ENTRYPOINT ["/app/.venv/bin/python", "/app/aio/entrypoint.py"]
