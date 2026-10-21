---
description: Core AI-Native architecture, KV prefix cache alignment, and zero-secrets Git hygiene invariants.
trigger: always_on
---

# AI-Native Workspace Invariants (`AGENTS.md`)

1. **Deterministic Boundaries First:** Never use an LLM prompt for exact validation, secret redaction, or destructive command blocking when pure Python code or a `PreToolUse` / `Stop` hook enforces it with `100%` determinism.
2. **Static-Prefix-First Prompt Layout:** Keep `System Identity -> Always-On Rules -> Sorted Tool Schemas -> Sorted Skill Index` static at the top of the prompt; place dynamic timestamps and session UUIDs at the tail to preserve `>85%` 64-token KV-cache block hits.
3. **Rule Budget Discipline (`<= 20,000` Tokens):** Keep `always_on` rules concise (`<24,000` bytes per file); place deep domain playbooks in progressive `SKILL.md` bundles (`~40` startup tokens).
4. **Zero Browser Blocking Alerts:** Never use `window.alert()`, `window.confirm()`, or `window.prompt()` in web UIs or sidecars; use `<dialog>` modals and `role="status"` toasts.
5. **Prefix-Matchable Sandbox Commands:** Invoke binaries directly (`pytest`, `uv run python ...`) without `$(...)` or `eval` wrappers so sandbox approvals generalize cleanly.
