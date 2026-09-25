"""AI Writer Authoring Studio ADK Agent Package (`ai_writer_agent`).

Exports `agent` and `root_agent` so `uv run adk web` discovers the
4-Stage `SequentialAgent` + `LoopAgent` pipeline automatically.
"""

from . import agent
from .agent import root_agent

__all__ = ["agent", "root_agent"]
