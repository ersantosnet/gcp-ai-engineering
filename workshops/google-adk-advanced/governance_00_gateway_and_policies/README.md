# 🏛️ Lesson: Enterprise Governance with Agent Gateway & Policy Engine

> ⏱️ **Estimated Time:** 30 mins | 📊 **Level:** Advanced | 💰 **Cost:** Free Tier / Vertex AI

## 💡 Why This Matters

As organizations scale to dozens of agents and MCP servers, security teams need centralized ingress/egress controls (**Agent Gateway**) and deterministic + natural-language policy guardrails (**Policy Engine**) that intercept out-of-policy tool executions before side effects occur.

## 🌟 Architecture & Flow

```mermaid
flowchart LR
    User(["User Request"]) --> GW["Agent Gateway<br/>(AuthN, Rate Limits, Region ACLs)"]
    GW --> Agent["GovernedSupportAgent"]
    Agent --> PE["Policy Engine (before_tool_callback)<br/>Max Refund <= $500 USD"]
    PE -->|"Allowed"| Tool["issue_customer_refund()"]
    PE -->|"Blocked"| Deny["BLOCKED_BY_POLICY_ENGINE"]
```

## 🚀 How to Run

```bash
cd workshops/google-adk-advanced/governance_00_gateway_and_policies
uv run python agent_noweb.py --offline
```

## 📚 Official Documentation & References

- [Google ADK Callbacks & Guardrails](https://adk.dev/callbacks/)
- [Gemini Enterprise Access Control & Governance](https://docs.cloud.google.com/gemini/enterprise/docs/access-control)
