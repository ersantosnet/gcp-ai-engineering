---
name: data-context-verifier
description: Validate Open Knowledge Format (OKF v0.2) Context Sets, Data Quality YAML specs, schema-join EntryLinks, and parameterized ExampleQuery definitions in CI before publishing to Knowledge Catalog or Conversational Analytics.
---

# Data Context Verifier Skill

Use this verification checklist whenever a pull request modifies catalog metadata, OKF Context Sets, or Data Agent authored context:

1. **OKF `v0.2` Trust Signals:** Confirm every Markdown document carries YAML frontmatter with `provenance`, ISO-8601 `stale_after`, and `attestation` or `verified`. Never hand-edit tool-managed `catalog.yaml` (owned by `@google-cloud/kcmd`).
2. **`schema-join` Aspect Rule:** Confirm every `entryLinkTypes/schema-join` payload carries **exactly one** aspect — the mandatory system aspect `dataplex-types.global.schema-join` with non-empty `data.joins` — and zero extra custom aspects.
3. **Auto DQ Rules-as-Code:** Deserialize every `data/dq_rules/*.yaml` file against `dataplex_v1.DataQualitySpec.from_json` and verify `${data()}` SQL assertions.
4. **Data Agent Context Hygiene:** Confirm `<= 20` sources (hard cap `100`), read-only `ExampleQuery` templates with typed `QueryParameter` definitions, and zero retired Gemini model IDs.
5. **Regression Eval Gate:** Compare candidate context against `data/eval_golden_20.jsonl` using paired bootstrap 95% confidence intervals (`kc_ai_lab.eval_metrics.paired_bootstrap_ci`) before promoting changes.
