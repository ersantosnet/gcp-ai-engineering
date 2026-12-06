# Cheatsheet 07 — ADK `2.15.0`, Hosted Remote MCP, Safety & FinOps

## Three Hosted Remote MCP Endpoints (15 Unique Tools, Stateless `2026-07-28`)

| Endpoint | Unique Tools |
| :--- | :--- |
| `https://dataplex.googleapis.com/mcp` | `search_entries`, `lookup_context`, `lookup_entry` |
| `https://dataplex.googleapis.com/mcp/data-products` | `create_data_product`, `get_data_product`, `list_data_products`, `update_data_product`, `delete_data_product`, `create_data_asset`, `get_data_asset`, `list_data_assets`, `update_data_asset`, `delete_data_asset`, `get_operation` |
| `https://datalineage.googleapis.com/mcp` | `search_lineage` |

- **Local MCP Toolbox (`google-adk[toolbox]` / `toolbox-adk==1.4.0`):** `toolbox --prebuilt dataplex --stdio` (`v0.31.0+`, `DATAPLEX_PROJECT`) exposes **`search_aspect_types`**. Lineage requires `--config` YAML.

## Canonical Google ADK `2.15.0` Imports

```python
from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset, get_bigquery_skill, search_tool, data_insights_tool
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.integrations.discovery_engine import CheckGroundingClient, FactChunk, GroundingLimits
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryAgentAnalyticsPlugin
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.adk.tools.toolbox_toolset import ToolboxToolset
from google.adk.workflow import START, FunctionNode, Workflow
```

- **Banned legacy imports/classes:** `google.adk.tools.bigquery`, `google.adk.integrations.data_agent` (does not exist), `AgentNode` (does not exist — wire `LlmAgent` directly), `SequentialAgent`, `ParallelAgent`, `LoopAgent`.
- **Always pin read-only defaults:** `WriteMode.BLOCKED` and `DataAgentToolConfig(enable_data_agent_modification=False)`.

## Three-Layer Safety & Zero-Content Telemetry

| Layer | Mechanism | Provisioning | Failure Mode |
| :---: | :--- | :--- | :--- |
| **1** | Metadata Gate (`before_tool_callback`) + `sql_guard` | Python (`kc_ai_lab`) | Block at **`0 B`** billed |
| **2** | Cloud DLP v2 (`kc-ai-workshop-dlp-deid`) | **Terraform** | De-identify PII **strictly first**; sum `transformation_summaries` |
| **3** | Regional Model Armor (`kc-ai-workshop-ma-guard`) | **Python SDK** (`modelarmor.<region>.rep.googleapis.com`) | Fail closed on `MATCH_FOUND`; **never** alter global floor settings |

- Telemetry privacy env vars: `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT`.

## FinOps Quick Formulas

- **BigQuery minimum scan cap:** `maximum_bytes_billed >= 52_428_800` (`50 MiB`; BQ bills `10 MiB` min/table).
- **`DATA_DOCUMENTATION` billable output tokens:** `candidatesTokenCount + thoughtsTokenCount` (**thinking tokens bill as output**).
- **Lineage cost label:** `goog-dataplex-workload-type: LINEAGE`.
- **Pricing snapshot freshness:** `kc_ai_lab/pricing.json` warns after **`90` days**.

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the Apache License, Version 2.0.
