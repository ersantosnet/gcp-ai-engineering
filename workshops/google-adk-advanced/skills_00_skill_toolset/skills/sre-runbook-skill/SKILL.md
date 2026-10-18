---
name: sre-runbook-skill
description: Standard Operating Procedure (SOP) for triaging SEV-1 and SEV-2 production incidents and checking error-budget burn rates.
---

# SRE Incident Triage Runbook Skill

When triaging a production incident:
1. Classify severity (`SEV-1` if customer checkout/payment error rate > 2%, else `SEV-2`).
2. Consult `references/slo_policy.md` via `load_skill_resource` for exact error-budget burn-rate thresholds and escalation SLAs.
3. Recommend immediate mitigation (rollback, traffic drain, or read-replica promotion).
