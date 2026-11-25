# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# Licensed under the Apache License, Version 2.0

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=8080 \
    UVICORN_HOST=0.0.0.0 \
    ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false \
    GEMINI_MODEL=gemini-3.8-flash \
    GEMINI_MODEL_LOCATION=global

WORKDIR /code

COPY --from=ghcr.io/astral-sh/uv:0.8.13 /uv /usr/local/bin/uv

COPY ./pyproject.toml ./README.md ./
COPY ./app ./app

RUN uv sync --no-dev

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)" || exit 1

CMD ["uv", "run", "uvicorn", "app.fast_api_app:app", "--port", "8080"]
