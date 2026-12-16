# RailGuard AI API (research prototype; not an operational railway system).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
RUN useradd --create-home --uid 10001 railguard

# Install dependencies first so code changes reuse the cached layer.
COPY pyproject.toml README.md LICENSE ./
COPY src/railguard/__init__.py src/railguard/__init__.py
RUN pip install -e ".[postgres]"

COPY src ./src
COPY configs ./configs
COPY scripts ./scripts

USER railguard
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=6 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"
CMD ["uvicorn", "railguard.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
