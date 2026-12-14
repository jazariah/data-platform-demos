FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Build context is repo root (see docker-compose.yml)
COPY generator/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY generator/app ./app
COPY config/index-template.json ./config/index-template.json

CMD ["python", "-m", "app.main"]
