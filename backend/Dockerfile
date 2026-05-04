FROM python:3.12-slim

WORKDIR /app

# System deps for lxml, psycopg2, pdfplumber
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libxml2-dev \
    libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies first (layer cache)
COPY pyproject.toml .
# Dummy backend package so pip install -e works
RUN mkdir -p backend/app && touch backend/__init__.py backend/app/__init__.py
RUN pip install --no-cache-dir -e ".[dev]"

# Copy actual source
COPY backend/ ./backend/
COPY backend/alembic/ ./backend/alembic/

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

# Default: run FastAPI. Override via Railway service start command for celery.
CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
