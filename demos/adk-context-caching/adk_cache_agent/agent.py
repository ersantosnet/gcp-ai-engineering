"""Google ADK Agent & App Definition with ContextCacheConfig (`adk web` ready)."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.agents.context_cache_config import ContextCacheConfig
from google.adk.apps import App

from data.synthetic_knowledge_base import build_full_static_prefix

load_dotenv()

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
DEFAULT_TTL_SECONDS = int(os.getenv("DEFAULT_CACHE_TTL_SECONDS", "3600"))
DEFAULT_MIN_TOKENS = int(os.getenv("DEFAULT_CACHE_MIN_TOKENS", "2048"))
DEFAULT_CACHE_INTERVALS = int(os.getenv("DEFAULT_CACHE_INTERVALS", "10"))

root_agent = LlmAgent(
    name="atlas_context_caching_agent",
    model=MODEL_NAME,
    instruction=build_full_static_prefix(),
    description=(
        "Project Atlas Principal Cloud Architect Assistant demonstrating "
        "Implicit and Explicit Context Caching (60-min default TTL, 90% discount "
        "on cached tokens) over a ~7,450-token synthetic reference manual."
    ),
)

# Top-level ADK App configured with ContextCacheConfig (60-minute default TTL)
app = App(
    name="adk_cache_agent",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        ttl_seconds=DEFAULT_TTL_SECONDS,
        min_tokens=DEFAULT_MIN_TOKENS,
        cache_intervals=DEFAULT_CACHE_INTERVALS,
    ),
)
