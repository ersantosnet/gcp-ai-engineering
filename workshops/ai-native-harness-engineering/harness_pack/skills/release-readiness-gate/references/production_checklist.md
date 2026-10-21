# Production AI-Native Release Readiness Checklist

1. **Zero Secrets & Credential Hygiene:** `.env` ignored via `.gitignore`; only sanitized `.env.example` committed.
2. **Active Model Generation:** Uses GA Gemini 3 / 4 Series IDs (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-4-argon`, `gemini-embedding-2`).
3. **Rule Budget Health:** Every rule `< 24,000` bytes; aggregate `always_on` rules `< 20,000` tokens.
4. **6-Event Hook Coverage:** `SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `PostInvocation`, and `Stop` verified.
5. **UI Non-Blocking Standard:** Zero `window.alert()`, `window.confirm()`, or `window.prompt()` calls in frontend assets.
6. **OWASP Agentic Controls:** Capability taint gate (`ASI02`), SPIFFE/OAuth 2.1 (`ASI03`), schema validation (`ASI08`), and `Stop` DoD gate (`ASI10`) active.
