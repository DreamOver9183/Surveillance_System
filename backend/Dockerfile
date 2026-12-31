FROM python:3.12-slim AS base

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 libxcb1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

# 測試映像：docker compose --profile test run --rm --build backend-test
FROM base AS test
COPY requirements-dev.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-dev.txt
COPY app ./app
COPY scripts ./scripts
COPY tests ./tests
CMD ["pytest", "-q"]

FROM base AS runtime
COPY app ./app
COPY scripts ./scripts

EXPOSE 8000

# exec 讓 uvicorn 成為 PID 1，才收得到 docker stop 的 SIGTERM
CMD ["sh", "-c", "python -m app.migrate && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --timeout-graceful-shutdown 3"]
