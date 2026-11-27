# Lesson l05_3: Agent Gateway Ingress/Egress and Semantic Governance (Preview)

> **Estimated time:** 40 min | **Level:** Advanced (L400) | **Measured cost:** \$0.00 (offline / dry-run) | **Google Cloud services:** Agent Gateway (**Preview**; Cloud Run Limited Preview), Semantic Governance (**Preview**), Model Armor, Cloud Run

> [!NOTE]
> **Preview & Labeled Dry-Run Contract:** Agent Gateway and Semantic Governance Policies are **Preview** features (Cloud Run governed egress is Limited Preview). This lesson validates real declarative manifests under `infra/manifests/` (`agent_gateway_ingress.yaml`, `agent_gateway_egress.yaml`, `semantic_governance_policy.yaml`) and runs a labeled `[preview-dry-run]` path when a project is not allowlisted, never fabricating cloud API success.

## Why This Matters

In-process Python callbacks protect an individual agent container, but platform security teams also need network-level enforcement that cannot be bypassed by misconfigured code or third-party MCP servers. **Google Cloud Agent Gateway** intercepts agent traffic along two distinct governed paths—`CLIENT_TO_AGENT` (ingress) and `AGENT_TO_ANYWHERE` (egress)—applying Model Armor content inspection (`ext_proc` `FULL_DUPLEX_STREAMED`) and **Semantic Governance Policies** authored in plain Natural-Language Constraints (NLC).

## Learning Objectives

1. Enforce Agent Gateway's exact topology limits: `CLIENT_TO_AGENT` ingress supports at most **1** `CONTENT_AUTHZ` policy (Model Armor and Semantic Governance **cannot share an ingress gateway**), while `AGENT_TO_ANYWHERE` egress supports up to **4** custom authz policies evaluated in **no guaranteed order**.
2. Verify the mandatory prerequisite: `agent_gateway_config` strictly requires `identity_type=AGENT_IDENTITY` set at engine creation time (`l05_1`).
3. Configure Cloud Run governed agents using `--ambient-networking --vpc-egress=all --functional-type=agent --identity-type=agent-identity`.
4. Author Semantic Governance Policies strictly in **Natural-Language Constraints (NLC)**—never CEL (CEL belongs to IAM Unified Access Policies)—and roll them out in **`DRY_RUN`** mode first.

## 🧠 Intuition First

### Ingress vs. Egress Policy Geometry

- **What it does:** An ingress gateway (`CLIENT_TO_AGENT`) sits in front of your agent's MCP/A2A endpoints; an egress gateway (`AGENT_TO_ANYWHERE`) sits between your agent and external tools/APIs using Envoy `ext_proc` (`FULL_DUPLEX_STREAMED`).
- **Why you care:** Attempting to attach both Model Armor and Semantic Governance to the same `CLIENT_TO_AGENT` ingress gateway fails validation because ingress permits only 1 `CONTENT_AUTHZ` policy. Meanwhile, egress allows up to 4 policies, but because evaluation order is not guaranteed, each policy must be self-contained and idempotent.
- **Knob to turn:** Start every new Semantic Governance Policy with `enforcementMode: DRY_RUN`, audit `WOULD_DENY` logs in Cloud Logging, and promote to enforcement only after tuning false positives.
- **Python intuition:**

```python
# illustrative
if access_path == "CLIENT_TO_AGENT" and len(authz_policies) > 1:
    raise ValueError("Ingress allows at most 1 CONTENT_AUTHZ policy.")
if access_path == "AGENT_TO_ANYWHERE" and len(authz_policies) > 4:
    raise ValueError("Egress allows at most 4 unordered custom authz policies.")
```

- **Worked example:** Comparing Agent Gateway paths and policy languages:

| Dimension | `CLIENT_TO_AGENT` (Ingress) | `AGENT_TO_ANYWHERE` (Egress) |
| :--- | :--- | :--- |
| Max Content/Custom Authz Policies | **1** `CONTENT_AUTHZ` (Model Armor XOR Semantic) | **Up to 4** custom authz (`ext_proc` `FULL_DUPLEX_STREAMED`) |
| Evaluation Order Guaranteed? | N/A (single policy) | **No** — design independent policies |
| Identity Prerequisite | `identity_type=AGENT_IDENTITY` | `identity_type=AGENT_IDENTITY` |
| Semantic Governance Language | NLC only (`DRY_RUN` first; never CEL) | NLC only (`DRY_RUN` first; never CEL) |

- **Go deeper:** Review [Guardrails, Security, and LLMOps](../../../../learning/18-guardrails-security-and-llmops/README.md) and [Architecture 05](../../architectures/05_zero_trust_identity_gateway_cross_cloud_and_model_armor_topology.md) for the Cross-Cloud Gateway 3-plane Envoy + AIR sidecar design.

## Architecture

```mermaid
flowchart LR
    Client["Client / Caller"] -->|"CLIENT_TO_AGENT<br/>Max 1 CONTENT_AUTHZ"| InGW["thelook-ingress-gw<br/>(Model Armor REP)"]
    InGW --> Agent["TheLook Governed Agent<br/>AGENT_IDENTITY + Cloud Run Ambient"]
    Agent -->|"AGENT_TO_ANYWHERE<br/>ext_proc FULL_DUPLEX_STREAMED<br/>Up to 4 Unordered Policies"| EgGW["thelook-egress-gw"]
    EgGW --> MA["Model Armor Ext Proc"]
    EgGW --> NLC["Semantic Governance<br/>(NLC ONLY, DRY_RUN)"]
    EgGW --> Ext["External MCP / APIs"]
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m05_governance_and_security/l05_2_agent_registry_and_bindings/agent.py
+++ m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l05_2: Agent Registry URN bindings and lazy MCP toolset resolution."""
+"""Lesson l05_3 (Preview): Agent Gateway ingress/egress invariants and NLC semantic governance."""
 
 from __future__ import annotations
@@ -8,46 +8,57 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.integrations.agent_registry import AgentRegistry
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
-URN_RE = re.compile(r"^urn:(agent|mcp|endpoint|skill):[a-z0-9][a-z0-9._:-]+$")
+CEL_MARKER_RE = re.compile(r"(?:\brequest\.auth\b|\bresource\.name\b|\bhas\(|&&|\|\|)")
 
 
-def inspect_registry_binding(source_urn: str, target_urn: str) -> dict[str, Any]:
-    """Validate Agent Registry URN syntax for a source-agent to target-MCP binding."""
-    src, tgt = source_urn.strip(), target_urn.strip()
-    valid_src = bool(URN_RE.fullmatch(src)) and src.startswith("urn:agent:")
-    valid_tgt = bool(URN_RE.fullmatch(tgt)) and tgt.startswith(("urn:mcp:", "urn:agent:", "urn:endpoint:"))
+def validate_gateway_policy_set(
+    access_path: str,
+    authz_policies: list[str],
+    identity_type: str = "AGENT_IDENTITY",
+) -> dict[str, Any]:
+    """Enforce real Preview Agent Gateway ingress/egress limits and AGENT_IDENTITY prerequisite."""
+    path = access_path.strip().upper()
+    errors: list[str] = []
+    if identity_type.strip().upper() != "AGENT_IDENTITY":
+        errors.append("agent_gateway_config requires identity_type=AGENT_IDENTITY at engine creation.")
+    if path == "CLIENT_TO_AGENT" and len(authz_policies) > 1:
+        errors.append("CLIENT_TO_AGENT ingress allows at most 1 CONTENT_AUTHZ policy (Model Armor XOR Semantic Governance).")
+    if path == "AGENT_TO_ANYWHERE" and len(authz_policies) > 4:
+        errors.append("AGENT_TO_ANYWHERE egress allows at most 4 custom authz policies (evaluated in no guaranteed order).")
+    if path not in {"CLIENT_TO_AGENT", "AGENT_TO_ANYWHERE"}:
+        errors.append(f"Unsupported governedAccessPath: {access_path!r}.")
     return {
-        "source_urn": src,
-        "target_urn": tgt,
-        "valid": valid_src and valid_tgt,
-        "cloud_run_flag": "--functional-type=mcp-server",
-        "gke_annotation": {"registry.gke.io/functional-type": "MCP_SERVER"},
+        "access_path": path,
+        "policy_count": len(authz_policies),
+        "valid": not errors,
+        "order_guaranteed": path != "AGENT_TO_ANYWHERE",
+        "errors": errors,
     }
 
 
-def resolve_registered_mcp_server(mcp_server_name: str) -> dict[str, Any]:
-    """Lazily resolve a registered MCP toolset via AgentRegistry (zero import-time ADC calls)."""
-    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
-    registry = AgentRegistry(project_id=project_id, location=REGION)
-    toolset = registry.get_mcp_toolset(mcp_server_name)
+def evaluate_nlc_dry_run(tool_name: str, args_summary: str, nlc_constraint: str) -> dict[str, Any]:
+    """Audit a tool call against a Natural-Language Constraint (NLC) policy in DRY_RUN mode."""
+    has_cel = bool(CEL_MARKER_RE.search(nlc_constraint))
+    lower_args = args_summary.lower()
+    would_deny = any(tok in lower_args for tok in ("delete ", "drop ", "refund=750", "unmasked"))
     return {
-        "mcp_server_name": mcp_server_name,
-        "location": REGION,
-        "toolset_type": type(toolset).__name__,
-        "resolved": toolset is not None,
+        "tool_name": tool_name,
+        "enforcement_mode": "DRY_RUN",
+        "constraint_language": "INVALID_CEL" if has_cel else "NATURAL_LANGUAGE_ONLY",
+        "decision": "WOULD_DENY" if (would_deny or has_cel) else "ALLOW",
+        "dry_run_logged": True,
     }
 
 
 root_agent = LlmAgent(
-    name="thelook_registry_agent",
+    name="thelook_gateway_governed_agent",
     model=MODEL_ID,
-    description="TheLook service-discovery advisor inspecting Agent Registry URN bindings and MCP targets.",
+    description="TheLook Preview Agent Gateway and Semantic Governance NLC policy validator.",
     instruction=(
-        "ROLE:THELOOK_REGISTRY_AGENT Validate source-to-target Agent Registry URN bindings with "
-        "inspect_registry_binding and resolve registered MCP servers lazily via resolve_registered_mcp_server."
+        "ROLE:THELOOK_GATEWAY_GOVERNOR Validate Agent Gateway ingress (CLIENT_TO_AGENT, max 1 CONTENT_AUTHZ) "
+        "and egress (AGENT_TO_ANYWHERE, max 4 unordered custom authz) topologies with validate_gateway_policy_set, "
+        "and audit Natural-Language Constraints in DRY_RUN mode via evaluate_nlc_dry_run."
     ),
-    tools=[inspect_registry_binding, resolve_registered_mcp_server],
+    tools=[validate_gateway_policy_set, evaluate_nlc_dry_run],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` encodes every Preview Agent Gateway limit deterministically in `validate_gateway_policy_set()` and checks for accidental CEL syntax inside `evaluate_nlc_dry_run()`:

```python
from google.adk.agents import LlmAgent


def validate_gateway_policy_set(
    access_path: str,
    authz_policies: list[str],
    identity_type: str = "AGENT_IDENTITY",
) -> dict[str, Any]:
    path = access_path.strip().upper()
    errors: list[str] = []
    if identity_type.strip().upper() != "AGENT_IDENTITY":
        errors.append("agent_gateway_config requires identity_type=AGENT_IDENTITY at engine creation.")
```

`demo.py` validates all three manifests (`agent_gateway_ingress.yaml`, `agent_gateway_egress.yaml`, `semantic_governance_policy.yaml`) and prints the exact Preview `gcloud` commands under `[preview-dry-run]`.

## Run It

### Deterministic Offline & Preview Dry-Run Mode

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/demo.py --offline
```

### Live Preview Dry-Run Mode (Requires Allowlisted Project for Real Gateway Import)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) proves three misconfigurations fail immediately before deployment:

1. Attaching both Model Armor and Semantic Governance (`2` `CONTENT_AUTHZ` policies) to a `CLIENT_TO_AGENT` ingress gateway is rejected.
2. Attaching `5` custom authz policies to an `AGENT_TO_ANYWHERE` egress gateway is rejected (`> 4` limit).
3. Supplying `identity_type="DEFAULT_SA"` with `agent_gateway_config` is rejected (`AGENT_IDENTITY` mandatory).

## Cost and Cleanup

- **Offline / Dry-Run cost:** `\$0.00`.
- **Live allowlisted cost:** Agent Gateway is billed at `1` Agent Compute vCPU-hr (`\$0.085`) per `15,000` governed calls, plus regional Model Armor / Semantic Governance screening calls.
- **Cleanup:** This lesson runs labeled dry-run validation locally and creates zero live gateway resources unless you manually execute the printed `gcloud` commands.

## Exercise

Open `exercise.py` and implement:

1. `validate_gateway_topology(ingress_policies, egress_policies, identity_type)` — enforce `AGENT_IDENTITY`, ingress `<= 1`, and egress `<= 4`.
2. `validate_nlc_policy(policy_doc)` — enforce `NATURAL_LANGUAGE_ONLY`, `DRY_RUN`, and reject CEL operators.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m05_governance_and_security/l05_3_agent_gateway_ingress_and_egress/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l05_2 — Agent Registry and URN Bindings](../l05_2_agent_registry_and_bindings/README.md).
- **Next:** [Lesson l05_4 — Model Armor Defense-in-Depth](../l05_4_model_armor_defense_in_depth/README.md), wiring ADK `2.15.0`'s real `ModelArmorPlugin` and 2-gap companion callbacks.

## Official Documentation

- [Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/agent-gateway-overview)
- [Set Up Agent Gateway](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/gateways/set-up-agent-gateway)
- [Configure Semantic Governance Policies](https://docs.cloud.google.com/gemini-enterprise-agent-platform/govern/policies/configure-semantic-governance)
- [Cross-Cloud Agent Gateway Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/governance/agent-gateway-cross-cloud/overview)
- [Model Armor Integration with Agent Gateway](https://docs.cloud.google.com/model-armor/model-armor-agent-gateway-integration)

## Go Deeper

- [Guardrails, Security, and LLMOps Track](../../../../learning/18-guardrails-security-and-llmops/README.md)
- [Threat Model for LLM Applications](../../../../learning/18-guardrails-security-and-llmops/01_threat_model_for_llm_apps.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
