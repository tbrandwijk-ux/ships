# Build context: repository root (needs packages/schema and the uv workspace files).
FROM python:3.12-slim AS base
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
COPY testdata/hulls/wigley.step /srv/demo/wigley.step
ENV PATH=/opt/venv/bin:$PATH KEEL_DATA_DIR=/data KEEL_DEMO_HULL=/srv/demo/wigley.step
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "keel_geometry.app:app", "--host", "0.0.0.0", "--port", "8000"]
