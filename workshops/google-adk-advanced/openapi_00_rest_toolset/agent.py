"""Lesson: OpenAPI Specification & REST Tool Generation.

Demonstrates `OpenAPIToolset` which dynamically inspects an OpenAPI 3.0 specification
and generates callable `RestApiTool` instances without writing boilerplate wrapper code.
"""

import json
import os
from google.adk.agents import LlmAgent
from google.adk.tools.openapi_tool.openapi_spec_parser.openapi_toolset import OpenAPIToolset

spec_file = os.path.join(os.path.dirname(__file__), "openapi_spec.json")
with open(spec_file, "r", encoding="utf-8") as f:
  openapi_spec_dict = json.load(f)

# Initialize OpenAPIToolset from the specification dictionary
openapi_toolset = OpenAPIToolset(spec_dict=openapi_spec_dict)

root_agent = LlmAgent(
    name="WarehouseInventoryAgent",
    model="gemini-2.5-flash",
    description="Warehouse assistant with tools automatically generated from an OpenAPI 3.0 specification.",
    instruction=(
        "You are an automated warehouse management assistant. Use the generated OpenAPI REST tools "
        "(getProductCatalogItem and checkWarehouseStock) to look up product prices and stock availability."
    ),
    tools=[openapi_toolset],
)
