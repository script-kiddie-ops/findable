FROM python:3.13-slim-bookworm AS base

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app

WORKDIR /srv/findable

COPY pyproject.toml uv.lock README.en.md ./
COPY app ./app

RUN pip install --no-cache-dir "uv==0.11.13" \
    && uv sync --frozen --no-dev \
    && chown -R app:app /srv/findable

USER 10001

WORKDIR /srv/findable

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["uv", "run", "python", "-m", "findable.health", "/data/findable.sqlite"]

CMD ["uv", "run", "python", "-m", "findable.main", "/config/config.yaml"]