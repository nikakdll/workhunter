# Сборка из корня репозитория: docker compose build (context: ..)
FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CPU-only PyTorch (меньше образ, стабильнее в Docker)
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir \
    torch \
    --index-url https://download.pytorch.org/whl/cpu

COPY server/requirements-docker.txt /app/requirements-docker.txt
RUN pip install --no-cache-dir -r /app/requirements-docker.txt

COPY server /app/server

WORKDIR /app/server
ENV PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
