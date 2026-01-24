# =============================================================================
# Daily AI Scholar v2.0 - Backend Dockerfile
# Multi-stage build for optimized image size
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Builder
# -----------------------------------------------------------------------------
FROM python:3.11-slim AS builder

# Install uv for fast dependency management
RUN pip install --no-cache-dir uv==0.5.14

WORKDIR /code

# Copy dependency files first for better caching
COPY pyproject.toml README.md ./
COPY uv.lock* ./

# Install dependencies
RUN uv sync --frozen --no-dev

# -----------------------------------------------------------------------------
# Stage 2: Runtime
# -----------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libpq5 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash appuser

WORKDIR /code

# Copy virtual environment from builder
COPY --from=builder /code/.venv /code/.venv

# Copy application code
COPY ./app ./app
COPY ./alembic ./alembic
COPY ./alembic.ini ./

# Create directories for uploads and summaries
RUN mkdir -p /code/uploads /code/summaries && \
    chown -R appuser:appuser /code

# Set environment variables
ENV PATH="/code/.venv/bin:$PATH"
ENV PYTHONPATH="/code"
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Build arguments for versioning
ARG COMMIT_SHA=""
ENV COMMIT_SHA=${COMMIT_SHA}

ARG APP_VERSION=0.0.0
ENV APP_VERSION=${APP_VERSION}

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
