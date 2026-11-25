# Cheatsheet 06 — Model Armor Defense-in-Depth, Layers, and Endpoints

- **Module Alignment:** `m05_governance_and_security` (`l05_4_model_armor_defense_in_depth`)
- **Companions:** [Lecture 05](../lectures/05_zero_trust_identity_registry_gateway_and_model_armor.md) | [ADR 05](../architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md) | [Model Armor Workshop](../../model-armor/README.md)

> [!IMPORTANT]
> **Explicit Repository Blueprint Rule:** Running **Cloud DLP de-identification BEFORE regional Model Armor screening** is a **repository engineering standard** enforced in this workshop (not an official Model Armor API requirement). Additionally, live smoke tests screen strictly against regional templates and **never mutate project-wide global Floor Settings**.

## 1. Regional vs. Global Model Armor Endpoint Matrix

Calling templates or sanitization on the global endpoint fails with **`HTTP 403`**. Calling regional REP from inside a VPC requires **Private Service Connect (PSC)** — Private Google Access (PGA) produces `404` / TLS errors.

| Endpoint Hostname | Supported Operations | VPC Networking | Live Smoke Policy |
| :--- | :--- | :--- | :--- |
| `modelarmor.<LOCATION>.rep.googleapis.com` *(Regional REP)* | **ALL** template CRUD (`CreateTemplate`, `GetTemplate`, `DeleteTemplate`), `SanitizeUserPrompt`, `SanitizeModelResponse` | Requires **Private Service Connect (PSC)** inside VPC | **Required** for `l05_4` and Capstone `l07_2` (`us-central1`) |
| `modelarmor.googleapis.com` *(Global)* | **EXCLUSIVELY** project/folder/org Floor Settings (`GetFloorSetting`, `UpdateFloorSetting`) | Standard Google APIs | **PROHIBITED in `--live-gcp` smoke** (mutates entire project!) |

## 2. Four Model Armor Integration Layers

| Layer | Enforcement Point | IAM Role & Key Limits |
| :--- | :--- | :--- |
| **1. ADK `2.15.0` `ModelArmorPlugin`** | In-process `App(plugins=[ModelArmorPlugin(...)])` (`google.adk.integrations.model_armor`) | `roles/modelarmor.user`; screens text prompts, model responses, and tool outputs; pair with 2-gap callback below |
| **2. Agent Gateway Service Extension** | Network-level `ext_proc` callout on `CLIENT_TO_AGENT` (ingress `streamQuery`) or `AGENT_TO_ANYWHERE` (egress A2A/MCP) | `roles/modelarmor.calloutUser`; shares the single ingress `CONTENT_AUTHZ` slot (Model Armor XOR NLC) |
| **3. Google Cloud Managed MCP Floor** | Managed MCP servers (`GOOGLE_MCP_SERVER`) | `roles/modelarmor.floorSettingsAdmin`; uses **Floor Settings ONLY** and is locked to filter version `v1` |
| **4. Vertex AI `generateContent` Inline** | Direct Vertex AI inference call | Precedence order: **Explicit Template > Project/Folder/Org Floor Setting > Default** |

## 3. ADK `2.15.0` `ModelArmorConfig` Exact 8 Fields (`extra='forbid'`)

Import BOTH `ModelArmorPlugin` and `ModelArmorConfig` from **`google.adk.integrations.model_armor`** (`CL-169`, NOT `google.adk.plugins`):

| Field | Type / Default | Purpose |
| :--- | :--- | :--- |
| `prompt_template_name` | `str \| None = None` | Regional template resource name screening incoming user prompts |
| `response_template_name` | `str \| None = None` | Regional template resource name screening LLM responses |
| `tool_output_template_name` | `str \| None = None` | Regional template resource name screening text tool results |
| `input_blocked_message` | `str` | Safe fallback message returned when a prompt violates policy |
| `output_blocked_message` | `str` | Safe fallback message returned when a model response violates policy |
| `tool_output_blocked_message` | `str` | Error string returned in `{"error": ...}` when a tool output is blocked |
| `block_on_screening_failure` | `bool = True` | **Fail-closed default:** blocks turn if the Model Armor API errors or times out |
| `deidentify_sensitive_data` | `bool = False` | Enables Model Armor inline SDP de-identification on prompts/responses (NOT tool outputs!) |

## 4. Exact Two ADK `2.15.0` Plugin Gaps & Two-Gap Callback (`l05_4`)

| Gap in ADK `2.15.0` `ModelArmorPlugin` | Concrete Runtime Behavior | How `l05_4` Closes It |
| :--- | :--- | :--- |
| **Gap 1 — Text-Only Screening** | Skips `bytes`, `bytearray`, `memoryview`, `types.Blob`, and `types.FileData` parts | Callback extracts binary attachments and submits `ByteDataItem` with explicit `byteDataType` to regional `SanitizeUserPrompt` |
| **Gap 2 — Tool-Output Block Without De-ID** | `after_tool_callback` returns `{"error": tool_output_blocked_message}` instead of redacting PII inside tool results | Callback runs **Cloud DLP de-identification BEFORE Model Armor** (repo blueprint rule), counting redactions via `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` (`L2`) |

### `ByteDataItem` & SDP Limits Reference

| Limit / Config | Exact Bound or Requirement |
| :--- | :--- |
| **`ByteDataItem` payload size** | Minimum `69 B`, maximum `4 MB` (`65,536`-token extracted text ceiling; `< 3` words yields `NO_MATCH_FOUND`) |
| **`IMAGE` screening (`ByteDataItem`)** | **Preview on `us` and `eu` multi-regions ONLY** (`1` image per request) |
| **`SdpBasicConfig`** | Inspect-only with fixed built-in infoTypes (no custom redaction transformations) |
| **`SdpAdvancedConfig`** | Pairs `inspectTemplate` + `deidentifyTemplate` (`0.5 MB` payload limit); direct REST returns `deidentifyResult.data.text` for text only, while inline Agent Platform / Gemini Enterprise blocks rather than redacting |

## 5. Canonical Regional `ModelArmorPlugin` + DLP-First Snippet

```python
from google.adk.apps import App
from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin
from google.cloud import modelarmor_v1

# Always bind regional REP endpoint (NEVER global modelarmor.googleapis.com for templates!)
regional_client = modelarmor_v1.ModelArmorClient(
    client_options={"api_endpoint": f"modelarmor.{region}.rep.googleapis.com"}
)

ma_plugin = ModelArmorPlugin(
    config=ModelArmorConfig(
        prompt_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-prompt",
        response_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-response",
        tool_output_template_name=f"projects/{project_id}/locations/{region}/templates/thelook-tool",
        block_on_screening_failure=True,
        deidentify_sensitive_data=False,  # Repo blueprint rule: Cloud DLP de-identifies FIRST
    ),
    client=regional_client,
)

# Correct L2 Cloud DLP transformation count aggregation (NEVER use s.count!):
def count_dlp_findings(resp) -> int:
    return sum(r.count for s in resp.overview.transformation_summaries for r in s.results)

# Gap 1 helper: enforce ByteDataItem bounds before calling regional SanitizeUserPrompt
MIN_BYTE_ITEM_BYTES = 69
MAX_BYTE_ITEM_BYTES = 4 * 1024 * 1024  # 4 MB ceiling
IMAGE_PREVIEW_LOCATIONS = frozenset({"us", "eu"})

def validate_byte_data_item(payload: bytes, byte_data_type: str, location: str) -> None:
    if not (MIN_BYTE_ITEM_BYTES <= len(payload) <= MAX_BYTE_ITEM_BYTES):
        raise ValueError(f"ByteDataItem size {len(payload)} outside [69 B, 4 MB]")
    if byte_data_type == "IMAGE" and location not in IMAGE_PREVIEW_LOCATIONS:
        raise ValueError("IMAGE ByteDataItem screening is Preview on 'us' and 'eu' multi-regions only")

app = App(name="thelook_model_armor", root_agent=root_agent, plugins=[ma_plugin])
```

## 6. Model Armor Troubleshooting Matrix

| Observed Failure | Root Cause | Immediate Fix |
| :--- | :--- | :--- |
| `HTTP 403 PermissionDenied` calling `CreateTemplate` / `SanitizeUserPrompt` | Request sent to global `modelarmor.googleapis.com` | Set `api_endpoint="modelarmor.<REGION>.rep.googleapis.com"` |
| `404` or TLS handshake failure from VPC / GKE / Cloud Run | Routed to regional REP via Private Google Access (PGA) | Route regional REP over **Private Service Connect (PSC)** |
| `ImportError: ModelArmorPlugin` from `google.adk.plugins` | Wrong import module (`CL-169`) | Import from `google.adk.integrations.model_armor` |
| `AttributeError: 'TransformationSummary' object has no attribute 'count'` | Read `s.count` instead of iterating `s.results` (`L2`) | Use `sum(r.count for s in resp.overview.transformation_summaries for r in s.results)` |
| Tool output with email returns `{"error": ...}` instead of redacted output | ADK `2.15.0` `ModelArmorPlugin` blocks tool output without de-identifying | Run Cloud DLP de-identification in `after_tool_callback` first (repo blueprint rule) |
| Live smoke modifies org/project floor setting | Test called global `UpdateFloorSetting` | Restrict live smoke strictly to ephemeral regional templates tracked in `adk_lab.ledger` |

## 7. Deep-Dive Cross-Links

- [Model Armor Workshop — Framework Integrations (Vertex, ADK, LangChain)](../../model-armor/04_framework_integrations_vertex_adk_langchain/README.md)
- [Model Armor Workshop — Platform and Edge Integrations](../../model-armor/05_platform_and_edge_integrations/README.md)
- [Model Armor: Manage Templates](https://docs.cloud.google.com/model-armor/manage-templates)
- [Model Armor: Configure Floor Settings](https://docs.cloud.google.com/model-armor/configure-floor-settings)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
