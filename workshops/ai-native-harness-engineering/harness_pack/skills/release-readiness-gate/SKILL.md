---
name: release-readiness-gate
description: Verifies AI-Native release readiness across zero-secrets Git hygiene, active model IDs, UI alert bans, 6-event hooks, and OWASP Agentic guardrails.
license: Apache-2.0
compatibility: antigravity, google-adk>=2.9.0
---

# Release Readiness Gate Skill

Use this skill to perform a deterministic pre-release verification gate on any AI-native service or Antigravity plugin bundle.

## Step-by-Step Procedure

1. **Review the Production Gate Checklist:**
   Read [`references/production_checklist.md`](references/production_checklist.md) to verify all 6 release invariants.
2. **Execute the Release Gate Script:**
   Run [`scripts/check_release_gate.py`](scripts/check_release_gate.py) to validate the target bundle:
   ```bash
   python3 scripts/check_release_gate.py
   ```
3. **Enforce Zero-Exception Policy:**
   If any gate reports `passed: false`, block release promotion until remediated.
