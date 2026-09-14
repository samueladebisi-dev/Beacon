# --- build the web app
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- API + built web app in one image
FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 BEACON_ENV=production
WORKDIR /app/backend
RUN useradd --create-home --uid 10001 beacon
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY datasets/ /app/datasets/
COPY --from=web /web/dist ./static
RUN mkdir -p /app/backend/data && chown -R beacon /app
USER beacon
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/health').status==200 else 1)"
CMD ["sh", "-c", "alembic upgrade head && python -m scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
