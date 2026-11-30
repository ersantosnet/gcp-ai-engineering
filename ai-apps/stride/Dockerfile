# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# ============================================================================
# Stride — Production-Hardened Scale-to-Zero Cloud Run Container
# Serves FastAPI BFF + Vanilla ES-Module PWA on 0.0.0.0:${PORT:-8080}
# ============================================================================
FROM python:3.12-slim

ARG INSTALL_AI=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_NO_CACHE=1 \
    UV_COMPILE_BYTECODE=1 \
    PORT=8080 \
    WEB_UI_HOST=0.0.0.0 \
    WEB_UI_PORT=8080 \
    APP_ENV=production \
    STORAGE_BACKEND=firestore \
    LOCAL_DEV_AUTH=false

WORKDIR /app

# Install uv and pinned runtime dependencies into system site-packages
# without writing root-owned pip/uv caches or installing dev-only test tools.
# Optional `ai` extra (`google-genai`) is installed only when INSTALL_AI=true.
COPY .python-version pyproject.toml ./
RUN pip install --no-cache-dir uv \
    && if [ "$INSTALL_AI" = "true" ]; then \
         uv pip install --system --no-cache -r pyproject.toml --extra ai; \
       else \
         uv pip install --system --no-cache -r pyproject.toml; \
       fi \
    && rm -rf /root/.cache

# Copy only runtime package and static PWA assets (never .env, *.db, or tests/).
COPY stride ./stride
COPY static ./static

# Purge any stray host caches, SQLite files, or .env files, pre-compile clean
# bytecode, keep /app root-owned read-only, and switch to a non-root user.
RUN find /app -name "__pycache__" -type d -prune -exec rm -rf {} + \
    && find /app \( -name "*.py[cod]" -o -name "*.db*" -o -name "*.sqlite3*" -o -name ".env*" \) -delete \
    && python -m compileall -q /app/stride \
    && groupadd --gid 10001 strideuser \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin strideuser \
    && chmod -R go-w /app \
    && chmod -R a+rX /app

USER strideuser

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn stride.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
