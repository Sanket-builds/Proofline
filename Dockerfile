# The demo in one image: the app, the built website and the processed data. It needs no network when it runs.
# Build the data first (python -m pipeline.run). Do not publish the image: the data files hold the real names of individual contractors.
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PROOFLINE_CASES=/cases/cases.sqlite
WORKDIR /app
COPY requirements-app.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements-app.txt \
    && useradd --uid 10001 --no-create-home app && mkdir /cases && chown app /cases
COPY config ./config
COPY labels ./labels
COPY engine ./engine
COPY pipeline ./pipeline
COPY backend ./backend
COPY docs/demo ./docs/demo
COPY data/processed ./data/processed
COPY --from=web /web/dist ./frontend/dist
USER app
EXPOSE 8766
HEALTHCHECK --interval=10s --timeout=5s --start-period=40s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8766/api/health', timeout=4)"]
CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8766"]
