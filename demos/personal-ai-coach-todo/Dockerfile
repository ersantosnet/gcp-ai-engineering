# ============================================================================
# StrideAI — Ultra-Low-Cost Single-Container Cloud Run Dockerfile
# Serves both FastAPI BFF + Google ADK Coach + PWA Static Assets at $0 idle cost
# ============================================================================
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    STORAGE_BACKEND=firestore \
    WEB_UI_HOST=0.0.0.0 \
    WEB_UI_PORT=8080

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml ./
RUN uv pip install --system --no-cache \
    "fastapi>=0.115.0" \
    "google-adk>=1.0.0" \
    "google-cloud-firestore>=2.16.0" \
    "google-genai>=1.0.0" \
    "httpx>=0.27.0" \
    "pydantic>=2.7.0" \
    "python-dotenv>=1.0.1" \
    "uvicorn>=0.30.0"

COPY backend ./backend
COPY models ./models
COPY storage ./storage
COPY data ./data
COPY services ./services
COPY coach_agent ./coach_agent
COPY static ./static
COPY web_ui.py demo.py ./

# Run as non-root user per Principle of Least Privilege
RUN useradd --create-home --shell /bin/bash strideuser && chown -R strideuser:strideuser /app
USER strideuser

EXPOSE 8080

CMD ["uvicorn", "web_ui:app", "--host", "0.0.0.0", "--port", "8080"]
