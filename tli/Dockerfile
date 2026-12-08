# One image (ADR-0001): the React app is built into backend/static and served by FastAPI.
FROM node:22-slim AS web
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
# git: the laufwise engine is installed from its public repository, pinned to a commit (pyproject.toml)
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backend/pyproject.toml ./
COPY backend/app ./app
RUN pip install --no-cache-dir .
COPY backend/ ./
COPY --from=web /src/backend/static ./static
ENV PYTHONUNBUFFERED=1
# migrations first; the app refuses to start without sign-in or, in the preview, without a password
CMD alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips="*"
