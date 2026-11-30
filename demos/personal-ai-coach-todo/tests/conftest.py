"""Pytest configuration isolating unit tests from local `.env` overrides.

Ensures `uv run pytest -v` stays 100% offline, deterministic, and in-memory
even when a developer's local `.env` targets a live GCP project, persistent
SQLite file, or custom model overrides.
"""

from __future__ import annotations

import os

# Override before any application module imports `backend.config` (which calls `load_dotenv()`).
# `load_dotenv()` defaults to `override=False`, so pre-set env vars take precedence over `.env`.
os.environ["APP_ENV"] = "test"
os.environ["ENABLE_LIVE_LLM"] = "false"
os.environ["STORAGE_BACKEND"] = "sqlite"
os.environ["SQLITE_DB_PATH"] = ":memory:"
os.environ["GEMINI_FAST_MODEL"] = "gemini-3.5-flash-lite"
os.environ["GEMINI_COACH_MODEL"] = "gemini-3.8-flash"
