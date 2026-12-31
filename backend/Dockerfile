# Multi-stage production-oriented Dockerfile for Agrisaathi FastAPI Backend
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/usr/local/bin:$PATH"

RUN groupadd --system agrisaathi && useradd --system --gid agrisaathi --create-home agrisaathi

COPY --from=builder /install /usr/local
WORKDIR /app

COPY --chown=agrisaathi:agrisaathi app ./app
COPY --chown=agrisaathi:agrisaathi scripts ./scripts
COPY --chown=agrisaathi:agrisaathi knowledge ./knowledge

USER agrisaathi

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
