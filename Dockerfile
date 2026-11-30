# One image for hosted deploys (Railway and similar): the built web app and the API in one service,
# served by app.serve (web at /, API at /api). The worker runs the same image with
# `arq app.worker.WorkerSettings`. The VPS deploy uses docker-compose.prod.yml instead.

FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npx vite build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 WEB_DIST=/app/web_dist
# Pango/HarfBuzz for WeasyPrint (Indic shaping); Devanagari fonts are bundled in app/assets.
RUN apt-get update && apt-get install -y --no-install-recommends \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 curl \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --frozen --no-dev && useradd --create-home app && mkdir -p var && chown -R app var
COPY --from=web /web/dist /app/web_dist
ENV PATH="/app/.venv/bin:$PATH"
USER app
EXPOSE 8000
# Migrate, load the Sandbox demo into an empty database when DEMO_SEED=true (never erases), serve.
CMD ["sh", "-c", "alembic upgrade head && if [ \"$DEMO_SEED\" = \"true\" ]; then python -m scripts.seed_demo --if-empty; fi && exec uvicorn app.serve:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
