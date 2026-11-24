# ==============================================================================
# Production-Hardened Multi-Stage Dockerfile for Google Cloud Run
# ==============================================================================
# Best Practices Applied:
# - Minimal Debian slim base image for low CVE surface area
# - Non-root execution user for security compliance
# - Pre-compiled Python bytecode for accelerated cold starts
# - Standard PORT=8080 binding for Cloud Run ingress
# ==============================================================================

# Build Stage: Install build dependencies and wheels
FROM python:3.11-slim AS builder

WORKDIR /build

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Install compiler utilities if C-extensions are needed
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency specifications
COPY pyproject.toml ./

# Install uv for rapid package resolution and install dependencies
RUN pip install --no-cache-dir uv && \
    uv pip install --system --no-cache "google-adk>=2.0.0" "google-genai>=2.0.0" "fastapi" "uvicorn[standard]"

# Final Runtime Stage
FROM python:3.11-slim AS runtime

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PORT=8080 \
    PATH="/usr/local/bin:$PATH"

# Create a non-privileged user and group
RUN groupadd -r appgroup && useradd -r -g appgroup -u 1001 appuser

# Copy installed python libraries from builder stage
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application source code
# Inject runtime configuration and secrets via Cloud Run environment variables or Secret Manager (never bake .env files into the container image)
COPY agent.py ./agent.py

# Enforce secure ownership and switch to non-root user
RUN chown -R appuser:appgroup /app
USER appuser

EXPOSE 8080

# Healthcheck probe using a non-reserved Cloud Run path
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# Start ADK Web / FastAPI server
CMD ["uvicorn", "agent:app", "--host", "0.0.0.0", "--port", "8080"]
