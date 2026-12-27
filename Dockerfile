FROM node:22-alpine AS website
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend:/app DEMO_MODE=true
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY agents/ agents/
COPY --from=website /build/dist frontend/dist
RUN useradd --create-home app && mkdir -p data/sqlite data/uploads && chown -R app data
USER app
EXPOSE 8000
# One worker on purpose: the rate limiter and demo-seeding lock live in process memory.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
