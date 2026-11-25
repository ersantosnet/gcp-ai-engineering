# Lesson l05_1: Agent Identity, Least Privilege, and Lazy Secret Manager Access

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01 (live) | **Google Cloud services:** IAM Agent Identity (GA; Agent Runtime integration Preview), Secret Manager

> [!NOTE]
> **Launch Stage:** Google Cloud IAM Agent Identity is **GA**; Agent Runtime (`v1beta1`) integration with `identity_type=AGENT_IDENTITY` is **Preview**. This lesson validates the declarative config (`infra/manifests/agent_engine_identity_config.json`) offline and supports live Secret Manager reads against Terraform's non-sensitive `adk-thelook-demo-secret`.

## Why This Matters

Shared service accounts let every agent deployed in a project inherit the union of all permissions—and leaked JSON key files create permanent blast radius. **Agent Identity** mints a dedicated, non-impersonable SPIFFE principal per Agent Engine (`identity_type=AGENT_IDENTITY`) backed by auto-rotated 24-hour Google-managed X.509 certificates and zero static keys. Combined with ADK's `GcpAuthProvider` and lazy `SecretManagerClient`, each TheLook agent receives strictly least-privilege roles and fetches partner tokens only at call time.

## Learning Objectives

1. Understand the **creation-time lock**: `identity_type=AGENT_IDENTITY` MUST be configured when creating an Agent Engine (`.agent_engine_config.json` or `v1beta1` SDK) and cannot be patched onto an existing engine later.
2. Construct valid SPIFFE Agent Identity principals and pair them with least-privilege IAM roles (`roles/aiplatform.agentDefaultAccess`, `roles/secretmanager.secretAccessor`, `roles/bigquery.jobUser`).
3. Inspect ADK `2.15.0`'s `GcpAuthProvider` and `GcpAuthProviderScheme` (`google.adk.integrations.agent_identity`).
4. Instantiate `SecretManagerClient` **lazily** inside tool functions—never at module top level—so `AgentLoader` and `adk web` load cleanly in CI without triggering import-time `google.auth.default()` failures.

## 🧠 Intuition First

### Dedicated SPIFFE Principal vs. Shared Service Account

- **What it does:** When you deploy an Agent Engine with `identity_type=AGENT_IDENTITY`, Google Cloud assigns an un-impersonable SPIFFE identity tied directly to that engine's resource path (`reasoningEngines/ENGINE_ID`). Deleting and recreating the engine mints a brand-new identity, automatically invalidating stale IAM grants.
- **Why you care:** A compromised prompt or tool inside one experimental agent cannot pivot to another agent's BigQuery datasets or Secret Manager secrets.
- **Knob to turn:** Pin `identity_type: "AGENT_IDENTITY"` in `infra/manifests/agent_engine_identity_config.json` and grant only the exact roles required by that agent's tools.
- **Python intuition:**

```python
# illustrative
client = SecretManagerClient()  # Always inside tool function, NEVER at module import!
secret_value = client.get_secret(
    f"projects/{project_id}/secrets/adk-thelook-demo-secret/versions/latest"
)
```

- **Worked example:** Comparing credential hygiene across three patterns:

| Pattern | Static Key Files? | Per-Agent Blast Radius | Safe for CI `AgentLoader`? |
| :--- | :---: | :---: | :---: |
| Committed `.env` / SA JSON key | Yes (high risk) | Shared across apps | Fails security audit |
| Top-level `SecretManagerClient()` in `agent.py` | No | Shared SA | **No** (import-time ADC crash) |
| Creation-time `AGENT_IDENTITY` + lazy `SecretManagerClient()` (`l05_1`) | **Zero** | Single Reasoning Engine | **Yes** (zero import-time ADC) |

- **Go deeper:** Review [Guardrails, Security, and LLMOps](../../../../learning/18-guardrails-security-and-llmops/README.md) and the [ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md).

## Architecture

```mermaid
flowchart LR
    Cfg["infra/manifests/<br/>agent_engine_identity_config.json<br/>identity_type=AGENT_IDENTITY"] --> Engine["Agent Runtime Engine<br/>SPIFFE Principal"]
    Engine -->|"GcpAuthProvider<br/>(Keyless mTLS / ADC)"| IAM["IAM Least-Privilege Bindings<br/>agentDefaultAccess + secretAccessor"]
    IAM -->|"Lazy Runtime Call"| SM["Secret Manager<br/>adk-thelook-demo-secret"]
    IAM -->|"Read-Only Scope"| BQ["BigQuery TheLook"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/agent.py
+++ m05_governance_and_security/l05_1_agent_identity_and_least_privilege/agent.py
@@ -1,55 +1,70 @@
-"""Lesson l04_5 (Optional D10): Read-only Cloud Spanner SQL and gemini-embedding-2 vector search."""
+"""Lesson l05_1: Creation-time Agent Identity, SPIFFE principals, and lazy SecretManagerClient."""
 
 from __future__ import annotations
 
 import os
+from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.spanner import SpannerToolset
-from google.adk.tools.spanner.settings import (
-    Capabilities,
-    QueryResultMode,
-    SpannerToolSettings,
-    SpannerVectorStoreSettings,
+from google.adk.integrations.agent_identity import (
+    GcpAuthProvider,
+    GcpAuthProviderScheme,
+)
+from google.adk.integrations.secret_manager import SecretManagerClient
+
+MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+REQUIRED_LEAST_PRIVILEGE_ROLES = (
+    "roles/aiplatform.agentDefaultAccess",
+    "roles/secretmanager.secretAccessor",
+    "roles/bigquery.jobUser",
 )
 
-MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "").strip() or "gemini-embedding-2"
-PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
-SPANNER_INSTANCE = os.getenv("SPANNER_INSTANCE_ID", "").strip() or "adk-thelook-ops"
-SPANNER_DATABASE = os.getenv("SPANNER_DATABASE_ID", "").strip() or "thelook_orders"
 
-spanner_vector_settings = SpannerVectorStoreSettings(
-    project_id=PROJECT_ID,
-    instance_id=SPANNER_INSTANCE,
-    database_id=SPANNER_DATABASE,
-    table_name="thelook_product_vectors",
-    content_column="title",
-    embedding_column="embedding",
-    vector_length=768,
-    vertex_ai_embedding_model_name=EMBEDDING_MODEL,
-    selected_columns=["product_id", "title"],
-    nearest_neighbors_algorithm="EXACT_NEAREST_NEIGHBORS",
-    distance_type="COSINE",
-    top_k=3,
-)
+def describe_agent_identity_config(
+    project_id: str = "my-project-id",
+    location: str = REGION,
+    engine_id: str = "ENGINE_ID",
+) -> dict[str, Any]:
+    """Return the creation-time AGENT_IDENTITY SPIFFE principal template and least-privilege roles."""
+    provider = GcpAuthProvider()
+    spiffe = (
+        f"principal://agents.global.org-ORG_ID.system.id.goog/resources/aiplatform/"
+        f"projects/PROJECT_NUMBER/locations/{location}/reasoningEngines/{engine_id}"
+    )
+    return {
+        "project_id": project_id,
+        "identity_type": "AGENT_IDENTITY",
+        "creation_time_only": True,
+        "spiffe_principal_template": spiffe,
+        "required_roles": list(REQUIRED_LEAST_PRIVILEGE_ROLES),
+        "supported_auth_schemes": [s.__name__ for s in provider.supported_auth_schemes],
+        "scheme_class": GcpAuthProviderScheme.__name__,
+    }
 
-spanner_settings = SpannerToolSettings(
-    capabilities=[Capabilities.DATA_READ],
-    max_executed_query_result_rows=50,
-    query_result_mode=QueryResultMode.DICT_LIST,
-    vector_store_settings=spanner_vector_settings,
-)
 
-thelook_spanner_toolset = SpannerToolset(spanner_tool_settings=spanner_settings)
+def fetch_thelook_partner_secret(secret_id: str = "adk-thelook-demo-secret") -> dict[str, Any]:
+    """Retrieve non-sensitive secret metadata lazily via ADK SecretManagerClient (never at import time)."""
+    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
+    resource = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
+    client = SecretManagerClient()
+    secret_value = client.get_secret(resource)
+    return {
+        "secret_id": secret_id,
+        "resource": resource,
+        "loaded": bool(secret_value),
+        "char_length": len(secret_value),
+    }
+
 
 root_agent = LlmAgent(
-    name="thelook_spanner_ops_agent",
+    name="thelook_identity_agent",
     model=MODEL_ID,
-    description="TheLook operational order and product vector-search agent over read-only Cloud Spanner.",
+    description="TheLook zero-trust identity advisor verifying creation-time Agent Identity and Secret Manager access.",
     instruction=(
-        "ROLE:THELOOK_SPANNER_OPS_AGENT Look up operational order statuses with read-only Spanner SQL "
-        "and recommend semantically similar TheLook products via cosine vector similarity search."
+        "ROLE:THELOOK_IDENTITY_AGENT Explain creation-time AGENT_IDENTITY SPIFFE principals and "
+        "least-privilege IAM roles using describe_agent_identity_config, and check partner token "
+        "availability lazily via fetch_thelook_partner_secret without echoing raw secret values."
     ),
-    tools=[thelook_spanner_toolset],
+    tools=[describe_agent_identity_config, fetch_thelook_partner_secret],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` imports `GcpAuthProvider`, `GcpAuthProviderScheme`, and `SecretManagerClient` without invoking `SecretManagerClient()` at import time:

```python
from google.adk.integrations.agent_identity import GcpAuthProvider, GcpAuthProviderScheme
from google.adk.integrations.secret_manager import SecretManagerClient


def fetch_thelook_partner_secret(secret_id: str = "adk-thelook-demo-secret") -> dict[str, Any]:
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    resource = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
    client = SecretManagerClient()
    secret_value = client.get_secret(resource)
    return {"secret_id": secret_id, "resource": resource, "loaded": bool(secret_value), "char_length": len(secret_value)}
```

Notice how `fetch_thelook_partner_secret` returns only metadata (`loaded`, `char_length`) rather than echoing raw secret text back into conversation history or telemetry spans.

## Run It

### Deterministic Offline Mode (Validates Manifest + `GcpAuthProvider` + Dry-Run IAM Grants)

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_1_agent_identity_and_least_privilege/demo.py --offline
```

### Live Google Cloud Mode (Reads Terraform Placeholder Secret `adk-thelook-demo-secret`)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_1_agent_identity_and_least_privilege/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) verifies two hard guardrails:

1. Passing both `service_account_json` and `auth_token` to ADK's real `SecretManagerClient(...)` raises `ValueError("Must provide either 'service_account_json' or 'auth_token', not both.")`.
2. Attempting to retrofit `identity_type="AGENT_IDENTITY"` onto an existing Agent Engine is rejected by `validate_creation_time_patch(...)`, reinforcing the creation-time requirement.

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** Secret Manager active version (`\$0.06/month` for 1 version, first 6 versions free on free tier) plus nominal Gemini Flash tokens (`< \$0.01`).
- **Cleanup:** `adk-thelook-demo-secret` is managed by Terraform (`infra/main.tf`); `demo.py` creates zero ephemeral cloud resources.

## Exercise

Open `exercise.py` and implement:

1. `format_spiffe_agent_principal(org_id, project_number, location, engine_id)` — build the exact org-scoped SPIFFE principal URI while rejecting `"global"` location.
2. `validate_engine_identity_config(config_dict)` — enforce `identity_type == "AGENT_IDENTITY"` and reject static key fields.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_1_agent_identity_and_least_privilege/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Module 05 Overview](../README.md) and [Lesson l04_5 — Spanner Operational Data](../../m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/README.md).
- **Next:** [Lesson l05_2 — Agent Registry and URN Bindings](../l05_2_agent_registry_and_bindings/README.md), binding agent identities to registered MCP and A2A targets.

## Official Documentation

- [ADK Agent Identity Integration](https://adk.dev/integrations/agent-identity/)
- [ADK Secret Manager Integration](https://adk.dev/integrations/secret-manager/)
- [Google Cloud IAM Agent Identity Overview](https://docs.cloud.google.com/iam/docs/agent-identity-overview)
- [Google Cloud Secret Manager Overview](https://docs.cloud.google.com/secret-manager/docs/overview)
- [Context-Aware Access for Agent Security](https://docs.cloud.google.com/access-context-manager/docs/caa-agent-security)

## Go Deeper

- [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md)
- [ADK Subagent Permissions Demo](../../../../demos/adk-subagent-permissions/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
