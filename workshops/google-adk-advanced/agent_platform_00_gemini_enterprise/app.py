"""Enterprise App Package for Gemini Enterprise Agent Platform.

Packages the root agent with App lifecycle settings, resumability configuration,
and enterprise platform compatibility for Vertex AI Agent Engine & Cloud Run.
"""

from google.adk.apps import App, ResumabilityConfig
from agent import root_agent

app = App(
    name="gemini_enterprise_governed_app",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
