# Architecture 02 — Cybernetic Harness Loop: Feed-Forward Guides & Feedback Sensors

> **Scope:** Closed-loop control architecture combining **Feed-Forward Guides** (anticipatory direction) with **Feedback Sensors** (post-action observation and self-correction) across all 6 Antigravity `hooks.json` events.

---

## 1. Closed-Loop Cybernetic Control Topology

```mermaid
sequenceDiagram
    autonumber
    participant User as Engineer / Host UI
    participant PreInv as PreInvocation & SessionStart Hook (Guide)
    participant Agent as Frontier Model (Gemini 3.8 Flash / 4 Argon)
    participant PreTool as PreToolUse Hook (Deterministic Guard)
    participant Sandbox as Sandboxed Tool / MCP / Skill Script
    participant PostTool as PostToolUse Hook (AST / Linter Sensor)
    participant StopHook as Stop & PostInvocation Hook (DoD Gate)

    User->>PreInv: Submit Engineering Task
    PreInv-->>Agent: {"injectSteps": ["Active Rules + Git Hygiene + Turn Budget"]}
    Agent->>PreTool: Propose Tool Call (run_command / edit_file / call_mcp_tool)
    alt Policy Violation (Secret or DROP TABLE)
        PreTool-->>Agent: {"decision": "deny", "reason": "Blocked destructive command"}
    else Safe or Rewritten Tool Call
        PreTool->>Sandbox: {"decision": "allow", "overwrite": {...}}
        Sandbox-->>PostTool: Raw Tool Result (stdout / file diff)
        PostTool->>PostTool: Run Fast Custom AST & Architectural Linter (<50ms)
        alt Linter Sensor Detects Violation
            PostTool-->>Agent: {"overwriteResult": "LINT_FAIL: Fix violation using pattern X"}
        else Clean Execution
            PostTool-->>Agent: {} (Preserve Original Output)
        end
    end
    Agent->>StopHook: Attempt to End Turn
    alt Definition-of-Done Incomplete (Unrun Tests)
        StopHook-->>Agent: {"decision": "continue", "reason": "Run verification suite first"}
    else All Verification Gates Pass
        StopHook-->>User: Deliver Verified Artifact & Response
    end
```

---

## 2. Feed-Forward Guides vs. Feedback Sensors Matrix

| Control Direction | Computational & Inferential Mechanism | Antigravity Implementation Primitives | Reliability & Token Impact |
| :--- | :--- | :--- | :--- |
| **Feed-Forward Guide (Anticipatory)** | Constrains or steers the model *prior* to action generation | `AGENTS.md`, `.gemini/rules/*.md`, `SKILL.md` progressive instructions, `SessionStart` & `PreInvocation` (`injectSteps`), `PreToolUse` (`allow`/`deny`/`ask`/`force_ask`/`overwrite`) | Prevents invalid actions up front (`100%` block rate when enforced in `PreToolUse`). |
| **Feedback Sensor (Closed-Loop)** | Observes actual environmental state *after* action execution and feeds structured remediation back into the loop | `PostToolUse` (`overwriteResult` with actionable linter hints), `PostInvocation` (`injectSteps`), `Stop` (`decision: "continue"` Definition-of-Done check) | Raises multi-step reliability from $p^k$ to $\left(1 - (1 - p)^{r+1}\right)^k > 99\%$. |

---

## 3. Related References
- [Cheatsheet 04: Antigravity Discovery Precedence & 20k Budgets](../cheatsheets/04_antigravity_discovery_precedence_and_20k_budgets.md)
- [Module 04.1: Cybernetic Harness Guides & Sensors](../04-harness-engineering-and-antigravity/01_cybernetic_harness_guides_and_sensors/README.md)
- [Module 04.3: Lifecycle Hooks Deterministic Guardrails](../04-harness-engineering-and-antigravity/03_lifecycle_hooks_deterministic_guardrails/README.md)
