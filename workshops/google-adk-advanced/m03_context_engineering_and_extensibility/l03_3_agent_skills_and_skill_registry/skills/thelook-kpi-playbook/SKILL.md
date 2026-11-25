---
name: thelook-kpi-playbook
description: Standard operating playbook for TheLook e-commerce category margin thresholds, return SLAs, and KPI escalation checks.
---

# TheLook KPI Audit Playbook

Follow these three progressive steps whenever an analyst requests a category margin or return-rate audit:

1. Confirm the target category (`Outerwear & Coats`, `Jeans`, or `Sweaters`) and reporting window.
2. Load `references/margin_thresholds.md` via `load_skill_resource` to retrieve authoritative gross margin floors and escalation bands.
3. Recommend pricing or inventory review whenever observed gross margin falls below the floor or 30-day return rate exceeds 12.0%.
