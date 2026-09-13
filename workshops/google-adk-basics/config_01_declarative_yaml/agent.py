"""Lesson: Declarative Low-Code Agents via YAML Configuration.

Demonstrates creating and initializing agents purely from external YAML manifests
using `google.adk.agents.config_agent_utils.from_config()`.

This enables prompt engineers, product managers, and enterprise teams to tune
prompts, instructions, and generation parameters without modifying Python source code.

Usage:
  - Interactive UI: `adk web` (discovers `root_agent.yaml` directly)
  - Standalone CLI: `uv run python agent_noweb.py`
"""

import os
from google.adk.agents import config_agent_utils

# Resolve path to the declarative YAML specification
config_path = os.path.join(os.path.dirname(__file__), "root_agent.yaml")

# -----------------------------------------------------------------------------
# Dynamic YAML Deserialization
# -----------------------------------------------------------------------------
# `from_config` reads the YAML manifest and instantiates the appropriate agent
# class specified by `agent_class` (defaulting to `LlmAgent`).
root_agent = config_agent_utils.from_config(config_path)

# -----------------------------------------------------------------------------
# 💡 Learning Note: Enterprise Benefits of Declarative YAML:
# -----------------------------------------------------------------------------
# 1. Separation of Concerns: Non-developer prompt engineers can iterate on prompts
#    in YAML without risk of breaking Python logic or deployment code.
# 2. Multi-Environment Overrides: Deploy dev, staging, and prod configurations
#    by pointing to environment-specific YAML files (e.g. `root_agent.prod.yaml`).
# 3. CI/CD Integration: Prompt diffs in pull requests are human-readable and
#    easy to review in code reviews.
