# Stage 1: Dependency builder stage
FROM python:3.12-slim AS builder

WORKDIR /app

# Install build dependencies required for certain Python binary wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Install dependencies into a separate prefix to minimize runner image size
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# Stage 2: Clean execution stage
FROM python:3.12-slim AS runner

WORKDIR /app

# Install runtime dependencies (libpq5 for Postgres client, netcat for entrypoint healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

# Copy installed libraries from the builder stage
COPY --from=builder /install /usr/local

# Copy application source code
COPY . .

# Grant execution permissions to the container entrypoint script
RUN chmod +x /app/entrypoint.sh

# Security Best Practice: Create and run as a non-privileged system user
RUN useradd -r -s /bin/false appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
