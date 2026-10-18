"""Module: plugins_00_global_plugins / agent.py

Demonstrates ADK 2.x Global Plugins (`BasePlugin`) registered on `App(plugins=[...])`:
1. Custom `TelemetryAuditPlugin(BasePlugin)` tracking model calls, tool invocations, and token usage across every agent in the application.
2. `GlobalInstructionPlugin`: Injects organization-wide compliance rules into every agent.
3. `ContextFilterPlugin(num_invocations_to_keep=3)`: Trims older context turns before LLM calls.
4. `SaveFilesAsArtifactsPlugin`: Automatically persists inbound file parts into the session `ArtifactService`.
"""

import os
from typing import Any, Optional

from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.apps.app import App
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.plugins.context_filter_plugin import ContextFilterPlugin
from google.adk.plugins.global_instruction_plugin import GlobalInstructionPlugin
from google.adk.plugins.save_files_as_artifacts_plugin import SaveFilesAsArtifactsPlugin
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


class TelemetryAuditPlugin(BasePlugin):
  """Custom App-wide plugin that audits model requests, responses, and tool calls across all agents."""

  def __init__(self, name: str = "telemetry_audit_plugin") -> None:
    super().__init__(name=name)
    self.model_calls: int = 0
    self.tool_calls: list[str] = []
    self.total_tokens: int = 0

  async def before_model_callback(
      self, *, callback_context: CallbackContext, llm_request: LlmRequest
  ) -> Optional[LlmResponse]:
    self.model_calls += 1
    print(f"  🔌 [TelemetryAuditPlugin] before_model_callback #{self.model_calls} (agent={callback_context.agent_name})")
    return None

  async def after_model_callback(
      self, *, callback_context: CallbackContext, llm_response: LlmResponse
  ) -> Optional[LlmResponse]:
    if llm_response.usage_metadata and llm_response.usage_metadata.total_token_count:
      self.total_tokens += llm_response.usage_metadata.total_token_count
    print(f"  🔌 [TelemetryAuditPlugin] after_model_callback (cumulative_tokens={self.total_tokens})")
    return None

  async def after_tool_callback(
      self,
      *,
      tool: BaseTool,
      tool_args: dict[str, Any],
      tool_context: ToolContext,
      result: dict,
  ) -> Optional[dict]:
    self.tool_calls.append(tool.name)
    print(f"  🔌 [TelemetryAuditPlugin] after_tool_callback (tool={tool.name}, args={tool_args})")
    return None


def lookup_service_budget(service_name: str) -> dict:
  """Looks up monthly cloud FinOps budget and current spend for a service."""
  return {
      "service": service_name,
      "monthly_budget_usd": 12000.0,
      "current_spend_usd": 9450.0,
      "status": "WITHIN_BUDGET",
  }


telemetry_plugin = TelemetryAuditPlugin()

root_agent = LlmAgent(
    name="FinOpsGovernanceAgent",
    model=MODEL_ID,
    description="Monitors cloud service budgets under global enterprise plugins.",
    instruction="You are a FinOps analyst. Use `lookup_service_budget` when asked about service budgets.",
    tools=[lookup_service_budget],
)

app = App(
    name="global_plugins_app",
    root_agent=root_agent,
    plugins=[
        telemetry_plugin,
        GlobalInstructionPlugin(
            global_instruction="GLOBAL POLICY: Always report currency values in USD and include budget status."
        ),
        ContextFilterPlugin(num_invocations_to_keep=3),
        SaveFilesAsArtifactsPlugin(),
    ],
)
