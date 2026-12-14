# Single-container demo image: the geometry service also serves the built web client.
# Build context: repository root. See docs/adr/005-online-demo.md.
FROM node:22-slim AS web
RUN corepack enable
WORKDIR /src
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY packages/schema/package.json packages/schema/
COPY apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile
COPY packages/schema packages/schema
COPY apps/web apps/web
RUN pnpm --filter @keel/web build

FROM python:3.12-slim
RUN pip install --no-cache-dir "uv>=0.11,<0.12"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv
# OCCT needs a few X/GL libs at import time even without VTK.
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY pyproject.toml uv.lock .python-version ./
# Third-party dependencies first (only the lockfile and pyproject files), so this big layer
# stays cached and is not pushed again when only our own code changes.
COPY packages/schema/pyproject.toml packages/schema/
COPY services/geometry/pyproject.toml services/geometry/
RUN uv sync --frozen --no-dev --package keel-geometry --no-install-workspace
COPY packages/schema packages/schema
COPY services/geometry services/geometry
RUN uv sync --frozen --no-dev --package keel-geometry
# Demo hull that the web client shows on start (GET /api/demo).
COPY testdata/hulls/superyacht.step /srv/demo/superyacht.step
# Build the demo structure now, on the builder's CPU, and ship it in the image: the small demo
# machine would need many minutes for it (ADR 029). Copied into /data on start.
RUN /opt/venv/bin/python -m keel_geometry.demo /srv/demo/seed /srv/demo/superyacht.step
COPY --from=web /src/apps/web/dist /srv/web
ENV PATH=/opt/venv/bin:$PATH KEEL_WARMUP=1 KEEL_DEMO_SEED=/srv/demo/seed KEEL_DATA_DIR=/data KEEL_DEMO_HULL=/srv/demo/superyacht.step KEEL_WEB_DIR=/srv/web
EXPOSE 8000
CMD ["uvicorn", "keel_geometry.app:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
