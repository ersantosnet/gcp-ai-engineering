"""Synthetic Enterprise Reference Corpus for Google ADK Context Caching Demo."""

from .synthetic_knowledge_base import (
    BENCHMARK_QUERIES,
    SYSTEM_INSTRUCTION_PREFIX,
    SYNTHETIC_ENTERPRISE_MANUAL,
    build_full_static_prefix,
    estimate_token_count,
)

__all__ = [
    "BENCHMARK_QUERIES",
    "SYSTEM_INSTRUCTION_PREFIX",
    "SYNTHETIC_ENTERPRISE_MANUAL",
    "build_full_static_prefix",
    "estimate_token_count",
]
