---
name: mcp-schema-slimmer
description: Audits MCP tool definitions and mcp_config.json manifests to detect eager token bloat and convert bulky servers to lazy call_mcp_tool loading.
license: Apache-2.0
compatibility: antigravity, google-adk>=2.9.0, mcp>=1.6.0
---

# MCP Schema Slimmer Skill

Activate this skill when an agent's Turn-0 context footprint is bloated by eager MCP tool schemas or when designing a new `FastMCP` server.

## Step-by-Step Procedure

1. **Consult the Token Budget Thresholds:**
   Read [`references/token_budget_guide.md`](references/token_budget_guide.md) to check the per-tool (`<= 250` tokens) and per-server (`<= 2,000` eager tokens) thresholds.
2. **Execute the Deterministic Token Auditor Script:**
   Run [`scripts/audit_mcp_tokens.py`](scripts/audit_mcp_tokens.py) to measure eager vs. lazy token consumption and generate a slimmed schema report:
   ```bash
   python3 scripts/audit_mcp_tokens.py --num-tools 40
   ```
3. **Apply Remediation:**
   Convert bulky servers (`>10` tools) to lazy `call_mcp_tool` discovery or split read-only reference payloads into MCP **Resources**.
