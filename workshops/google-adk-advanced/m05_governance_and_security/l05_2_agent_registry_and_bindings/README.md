# Lesson l05_2: Agent Registry, URN Bindings, and Auto-Registration

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01 (live) | **Google Cloud services:** Google Cloud Agent Registry (GA `v1`), Cloud Run, GKE

## Why This Matters

Hardcoding `http://127.0.0.1:8001` or raw Cloud Run URLs inside every agent breaks the moment a downstream MCP server or A2A specialist rotates endpoints, requires new OAuth scopes, or needs emergency revocation. **Google Cloud Agent Registry** (`v1` GA, replacing deprecated `ApiRegistry`) provides a central service catalog using canonical URNs (`urn:agent:...`, `urn:mcp:...`), explicit source-to-target authorization bindings (`bindings/*`), and zero-touch Cloud Run (`--functional-type=mcp-server`) and GKE (`registry.gke.io/functional-type: "MCP_SERVER"`) auto-registration.

## Learning Objectives

1. Resolve registered MCP toolsets and remote A2A agents through `google.adk.integrations.agent_registry.AgentRegistry` (`get_mcp_toolset()`, `get_remote_a2a_agent()`).
2. Avoid the import-time ADC trap: `AgentRegistry.__init__()` immediately calls `google.auth.default()`, so always instantiate it lazily inside runtime helpers or tool calls—never at module top level in `agent.py`.
3. Validate source-to-target URN bindings (`urn:agent:...` -> `urn:mcp:...`) alongside Cloud Run and GKE auto-registration metadata in `infra/manifests/agent_registry_binding.yaml`.
4. Verify fail-closed governance: deleting an authorization binding revokes access immediately rather than silently falling back.

## 🧠 Intuition First

### Service Catalog + Explicit Auth Bindings

- **What it does:** Platform teams register writable `services/*` (or let Cloud Run / GKE auto-register them), which synchronize into read-only `agents/*`, `mcpServers/*`, and `endpoints/*`. Governance admins then create `bindings/*` authorizing a specific `source` URN to invoke a specific `target` URN under a named `authProviderBinding` and least-privilege scopes.
- **Why you care:** Discovery and authorization stay decoupled from agent code. Revoking a binding cuts off access across every running agent replica without redeploying containers.
- **Knob to turn:** Add `--functional-type=mcp-server` on `gcloud run deploy` or `registry.gke.io/functional-type: "MCP_SERVER"` on GKE Services so infrastructure changes register automatically.
- **Python intuition:**

```python
# illustrative
registry = AgentRegistry(project_id=project_id, location="us-central1")
toolset = registry.get_mcp_toolset(
    f"projects/{project_id}/locations/us-central1/mcpServers/thelook-kpi-mcp"
)
```

- **Worked example:** Auto-registration flags across runtimes:

| Runtime Platform | Auto-Registration Mechanism | Registered Catalog Type |
| :--- | :--- | :--- |
| Vertex AI Agent Runtime | Zero-touch on deploy | `agents/*` (`urn:agent:...`) |
| Cloud Run | `gcloud run deploy --functional-type=mcp-server` | `mcpServers/*` (`urn:mcp:...`) |
| Google Kubernetes Engine | Annotation `registry.gke.io/functional-type: "MCP_SERVER"` | `mcpServers/*` (`urn:mcp:...`) |

- **Go deeper:** Review [MCP and A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb) to compare direct MCP URLs against registry-governed discovery.

## Architecture

```mermaid
flowchart LR
    CR["Cloud Run MCP Server<br/>--functional-type=mcp-server"] -->|"Auto-Register"| Reg["Google Cloud Agent Registry (v1)"]
    GKE["GKE Service<br/>registry.gke.io/functional-type: MCP_SERVER"] -->|"Auto-Register"| Reg
    Reg -->|"Binding: urn:agent -> urn:mcp<br/>+ authProviderBinding"| Agent["thelook_registry_agent<br/>(Lazy AgentRegistry Client)"]
    Agent -->|"get_mcp_toolset()"| CR
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_governance_and_security/l05_1_agent_identity_and_least_privilege/agent.py
+++ m05_governance_and_security/l05_2_agent_registry_and_bindings/agent.py
@@ -1,70 +1,53 @@
-"""Lesson l05_1: Creation-time Agent Identity, SPIFFE principals, and lazy SecretManagerClient."""
+"""Lesson l05_2: Agent Registry URN bindings and lazy MCP toolset resolution."""
 
 from __future__ import annotations
 
 import os
+import re
 from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.integrations.agent_identity import (
-    GcpAuthProvider,
-    GcpAuthProviderScheme,
-)
-from google.adk.integrations.secret_manager import SecretManagerClient
+from google.adk.integrations.agent_registry import AgentRegistry
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
 REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
-REQUIRED_LEAST_PRIVILEGE_ROLES = (
-    "roles/aiplatform.agentDefaultAccess",
-    "roles/secretmanager.secretAccessor",
-    "roles/bigquery.jobUser",
-)
+URN_RE = re.compile(r"^urn:(agent|mcp|endpoint|skill):[a-z0-9][a-z0-9._:-]+$")
 
 
-def describe_agent_identity_config(
-    project_id: str = "my-project-id",
-    location: str = REGION,
-    engine_id: str = "ENGINE_ID",
-) -> dict[str, Any]:
-    """Return the creation-time AGENT_IDENTITY SPIFFE principal template and least-privilege roles."""
-    provider = GcpAuthProvider()
-    spiffe = (
-        f"principal://agents.global.org-ORG_ID.system.id.goog/resources/aiplatform/"
-        f"projects/PROJECT_NUMBER/locations/{location}/reasoningEngines/{engine_id}"
-    )
+def inspect_registry_binding(source_urn: str, target_urn: str) -> dict[str, Any]:
+    """Validate Agent Registry URN syntax for a source-agent to target-MCP binding."""
+    src, tgt = source_urn.strip(), target_urn.strip()
+    valid_src = bool(URN_RE.fullmatch(src)) and src.startswith("urn:agent:")
+    valid_tgt = bool(URN_RE.fullmatch(tgt)) and tgt.startswith(("urn:mcp:", "urn:agent:", "urn:endpoint:"))
     return {
-        "project_id": project_id,
-        "identity_type": "AGENT_IDENTITY",
-        "creation_time_only": True,
-        "spiffe_principal_template": spiffe,
-        "required_roles": list(REQUIRED_LEAST_PRIVILEGE_ROLES),
-        "supported_auth_schemes": [s.__name__ for s in provider.supported_auth_schemes],
-        "scheme_class": GcpAuthProviderScheme.__name__,
+        "source_urn": src,
+        "target_urn": tgt,
+        "valid": valid_src and valid_tgt,
+        "cloud_run_flag": "--functional-type=mcp-server",
+        "gke_annotation": {"registry.gke.io/functional-type": "MCP_SERVER"},
     }
 
 
-def fetch_thelook_partner_secret(secret_id: str = "adk-thelook-demo-secret") -> dict[str, Any]:
-    """Retrieve non-sensitive secret metadata lazily via ADK SecretManagerClient (never at import time)."""
+def resolve_registered_mcp_server(mcp_server_name: str) -> dict[str, Any]:
+    """Lazily resolve a registered MCP toolset via AgentRegistry (zero import-time ADC calls)."""
     project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
-    resource = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
-    client = SecretManagerClient()
-    secret_value = client.get_secret(resource)
+    registry = AgentRegistry(project_id=project_id, location=REGION)
+    toolset = registry.get_mcp_toolset(mcp_server_name)
     return {
-        "secret_id": secret_id,
-        "resource": resource,
-        "loaded": bool(secret_value),
-        "char_length": len(secret_value),
+        "mcp_server_name": mcp_server_name,
+        "location": REGION,
+        "toolset_type": type(toolset).__name__,
+        "resolved": toolset is not None,
     }
 
 
 root_agent = LlmAgent(
-    name="thelook_identity_agent",
+    name="thelook_registry_agent",
     model=MODEL_ID,
-    description="TheLook zero-trust identity advisor verifying creation-time Agent Identity and Secret Manager access.",
+    description="TheLook service-discovery advisor inspecting Agent Registry URN bindings and MCP targets.",
     instruction=(
-        "ROLE:THELOOK_IDENTITY_AGENT Explain creation-time AGENT_IDENTITY SPIFFE principals and "
-        "least-privilege IAM roles using describe_agent_identity_config, and check partner token "
-        "availability lazily via fetch_thelook_partner_secret without echoing raw secret values."
+        "ROLE:THELOOK_REGISTRY_AGENT Validate source-to-target Agent Registry URN bindings with "
+        "inspect_registry_binding and resolve registered MCP servers lazily via resolve_registered_mcp_server."
     ),
-    tools=[describe_agent_identity_config, fetch_thelook_partner_secret],
+    tools=[inspect_registry_binding, resolve_registered_mcp_server],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` imports `AgentRegistry` cleanly and instantiates it only inside `resolve_registered_mcp_server()` so `AgentLoader` and `adk web` never invoke ADC during module discovery:

```python
from google.adk.integrations.agent_registry import AgentRegistry


def resolve_registered_mcp_server(mcp_server_name: str) -> dict[str, Any]:
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
    registry = AgentRegistry(project_id=project_id, location=REGION)
    toolset = registry.get_mcp_toolset(mcp_server_name)
    return {
        "mcp_server_name": mcp_server_name,
        "location": REGION,
        "toolset_type": type(toolset).__name__,
        "resolved": toolset is not None,
    }
```

In `demo.py`, both offline and live modes validate `infra/manifests/agent_registry_binding.yaml`, asserting valid `urn:mcp:` entries, Cloud Run flags, and GKE annotations before executing the agent turn.

## Run It

### Deterministic Offline Mode (Validates Manifest + URN Bindings)

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_2_agent_registry_and_bindings/demo.py --offline
```

### Live Google Cloud Mode (Requires Registered MCP Server in Agent Registry)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_2_agent_registry_and_bindings/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) validates two failure contracts:

1. Calling ADK's real `AgentRegistry(project_id="", location="")` raises `ValueError("project_id and location must be provided")` before any network call.
2. Removing a source-to-target binding from `bindings` immediately makes `authorize_via_bindings(...)` return `False` (fail-closed revocation).

## Cost and Cleanup

- **Offline cost:** `\$0.00`.
- **Live cost:** Agent Registry metadata reads incur negligible API cost plus nominal Gemini Flash tokens (`< \$0.01`).
- **Cleanup:** This lesson inspects declarative manifests (`infra/manifests/agent_registry_binding.yaml`) and creates zero ephemeral cloud resources in Stage 3.

## Exercise

Open `exercise.py` and implement:

1. `validate_registry_urn(urn)` — enforce `urn:{agent,mcp,endpoint,skill}:...` syntax and reject unknown namespaces.
2. `build_gke_mcp_annotations(service_name)` — emit `{"registry.gke.io/functional-type": "MCP_SERVER", ...}`.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_2_agent_registry_and_bindings/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l05_1 — Agent Identity and Least Privilege](../l05_1_agent_identity_and_least_privilege/README.md).
- **Next:** [Lesson l05_3 — Agent Gateway Ingress, Egress, and Semantic Governance](../l05_3_agent_gateway_ingress_and_egress/README.md) (Preview).

## Official Documentation

- [ADK Agent Registry Integration](https://adk.dev/integrations/agent-registry/)
- [Google Cloud Agent Registry Overview](https://docs.cloud.google.com/agent-registry/overview)
- [Manage Agent Registry Bindings](https://docs.cloud.google.com/agent-registry/manage-bindings)

## Go Deeper

- [MCP and A2A Protocols](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
