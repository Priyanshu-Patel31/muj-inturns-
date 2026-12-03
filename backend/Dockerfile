# MUJ INTURNS backend image (production-style).
# Build context is the backend/ folder. Secrets are NOT baked in: they arrive as environment
# variables when the container starts (see docker-compose.prod.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app

WORKDIR /app

# Dependencies first: this layer is rebuilt only when requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

# A normal user, so a bug or exploit in the app does not run as root inside the container.
RUN useradd --system --uid 10001 --no-create-home app \
    && mkdir -p /app/uploads \
    && chown app:app /app/uploads

COPY --chown=app:app . .
USER app

EXPOSE 5000

# One process, many threads: the in-memory rate limiter needs a single process to count correctly.
# waitress buffers request bodies, so its own cap is set just above Flask's 5 MB limit.
CMD ["waitress-serve", "--host=0.0.0.0", "--port=5000", "--threads=8", \
     "--max-request-body-size=6291456", "--call", "app:create_app"]
