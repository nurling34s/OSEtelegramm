FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml alembic.ini ./
COPY src ./src
COPY migrations ./migrations
RUN pip install .
# Миграции, затем бот (webhook, если задан WEBHOOK_URL).
CMD ["sh", "-c", "alembic upgrade head && python -m osebot"]
