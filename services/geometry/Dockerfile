# Build context: repository root (needs packages/schema and the uv workspace files).
FROM python:3.12-slim AS base
RUN pip install --no-cache-dir "uv>=0.11,<0.12"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv
# OCCT needs a few X/GL libs at import time even without VTK.
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY pyproject.toml uv.lock .python-version ./
COPY packages/schema packages/schema
COPY services/geometry services/geometry
RUN uv sync --frozen --no-dev --package keel-geometry
ENV PATH=/opt/venv/bin:$PATH KEEL_DATA_DIR=/data
VOLUME /data
EXPOSE 8000
CMD ["uvicorn", "keel_geometry.app:app", "--host", "0.0.0.0", "--port", "8000"]
