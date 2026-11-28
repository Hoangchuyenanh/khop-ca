FROM python:3.13-slim@sha256:7249d5587b78209a006dc4a3b5340678f84ea729239193aa559962cd8c1fce50

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    KHOPCA_MODEL_PATH=/opt/khopca-model KHOPCA_DB=/var/lib/khopca/sessions.sqlite3 \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PORT=8000

WORKDIR /app
COPY requirements-linux.lock .
RUN pip install --no-cache-dir -r requirements-linux.lock
COPY scripts/fetch_model.py ./scripts/fetch_model.py
RUN python scripts/fetch_model.py /opt/khopca-model \
    && useradd --create-home khopca \
    && install -d -o khopca -g khopca -m 0700 /var/lib/khopca
COPY khopca ./khopca
COPY data/demo ./data/demo

USER khopca
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/readyz', timeout=3).close()"]
CMD ["sh", "-c", "exec uvicorn khopca.app:create_app --factory --host 0.0.0.0 --port \"$PORT\" --no-access-log"]
