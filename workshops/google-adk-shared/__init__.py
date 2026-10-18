"""Shared utilities for Google ADK workshops (`workshops/google-adk-*`)."""

from .offline_llm import ScriptedLlm, configure_adk_execution, run_agent_cli

__all__ = ["ScriptedLlm", "configure_adk_execution", "run_agent_cli"]
