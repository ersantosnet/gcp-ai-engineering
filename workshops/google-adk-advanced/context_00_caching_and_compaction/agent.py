"""Module: context_00_caching_and_compaction / agent.py

Demonstrates ADK 2.x Context Engineering via `ContextCacheConfig` and `EventsCompactionConfig`
on `App(...)` (both marked `@experimental` in ADK 2.x).

Concepts Covered:
  - `ContextCacheConfig(cache_intervals=5, ttl_seconds=600, min_tokens=4096)`:
    Caches large static system instructions and shared context prefixes across turns (up to 90% input token discount).
    Note: Gemini 3 requires >= 4,096 cacheable tokens and activates cache creation/reuse starting on Turn 2+.
  - `EventsCompactionConfig(compaction_interval=3, overlap_size=1)`:
    Automatically summarizes older conversation turns when `compaction_interval` invocations accumulate,
    bounding context window growth while retaining `overlap_size` recent invocations verbatim.
"""

import os

from google.adk.agents import LlmAgent
from google.adk.apps.app import App, ContextCacheConfig, EventsCompactionConfig

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Build a >4,096-token reference corpus in the system instruction so Gemini 3
# satisfies the 4,096-token minimum required for context caching on Turn 2+.
REFERENCE_ARCHITECTURE_HANDBOOK = "\n".join(
    f"Section {i:03d}: Enterprise Cloud Reliability, FinOps & SLO Policy Standard #{i:03d} — "
    "All production microservices must enforce p99 latency < 250ms, 99.95% availability, "
    "idempotent retry budgets, regional failover across 3 zones, and zero hardcoded secrets."
    for i in range(1, 220)
)

root_agent = LlmAgent(
    name="EnterpriseArchitectureAdvisor",
    model=MODEL_ID,
    description="Advises on enterprise cloud reliability and FinOps using a cached handbook.",
    instruction=(
        "You are the Principal Cloud Architecture Advisor. Answer questions concisely "
        "using the following Enterprise Architecture Handbook:\n\n"
        f"{REFERENCE_ARCHITECTURE_HANDBOOK}"
    ),
)

# Wrap root_agent in an App configured with both ContextCacheConfig and EventsCompactionConfig
app = App(
    name="context_engineering_app",
    root_agent=root_agent,
    context_cache_config=ContextCacheConfig(
        cache_intervals=5,
        ttl_seconds=600,
        min_tokens=4096,
    ),
    events_compaction_config=EventsCompactionConfig(
        compaction_interval=3,
        overlap_size=1,
    ),
)
