FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY python /app/python
COPY backend /app/backend
COPY frontend/public/data/analysis /app/frontend/public/data/analysis

RUN python -m pip install --no-cache-dir -e "/app/python[assistant]" \
    && useradd --create-home --uid 10001 qial \
    && chown -R qial:qial /app

USER qial

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3).close()"

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
