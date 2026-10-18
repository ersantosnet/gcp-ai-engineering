"""Module: openapi_00_rest_toolset / agent.py

Demonstrates zero-code REST API tool generation using ADK's `OpenAPIToolset`
from an OpenAPI 3.0 specification dictionary.

Concepts Covered:
  - OpenAPI Specification Integration: Automatic conversion of standard Swagger/OpenAPI 3.0 JSON
    into callable LLM tool declarations.
  - Zero Boilerplate: Eliminates manual `requests` wrappers, schema parsing, and parameter validation.
  - Parameter Extraction: URL path parameters, query parameters, and JSON request bodies are
    automatically mapped from Gemini function call arguments.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Enterprise ERP/CRM integrations, logistics and warehouse inventory systems,
  internal microservice meshes with existing Swagger docs.
"""

import json
import os
from google.adk.agents import LlmAgent
from google.adk.tools.openapi_tool.openapi_spec_parser.openapi_toolset import OpenAPIToolset

spec_file = os.path.join(os.path.dirname(__file__), "openapi_spec.json")
with open(spec_file, "r", encoding="utf-8") as f:
  openapi_spec_dict = json.load(f)

# =====================================================================
# 1. OpenAPI Toolset Synthesis
# =====================================================================
# Parses all paths (e.g., /products/{id}, /stock) into executable RestApiTool instances.
openapi_toolset = OpenAPIToolset(spec_dict=openapi_spec_dict)

# =====================================================================
# 2. Warehouse Agent Definition
# =====================================================================
root_agent = LlmAgent(
    name="WarehouseInventoryAgent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="Warehouse assistant with tools automatically synthesized from an OpenAPI 3.0 specification.",
    instruction=(
        "You are an automated warehouse management assistant. Use the generated OpenAPI REST tools "
        "(`getProductCatalogItem` and `checkWarehouseStock`) to look up product details, pricing, "
        "and real-time stock levels across regional distribution centers."
    ),
    tools=[openapi_toolset],
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - OpenAPIToolset supports `headers` (e.g. {"Authorization": "Bearer <TOKEN>"}) for authenticated endpoints.
    # - tools can be filtered by operationId or tag if you only want to expose a subset of an API.
)
