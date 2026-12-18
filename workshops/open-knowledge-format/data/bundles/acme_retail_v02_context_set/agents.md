---
type: Context Set Index
title: Acme Retail Context Set Agent Entrypoint
description: Root consultation guide for the okf-retail-context-set OKF v0.2 Preview Context Set.
okf_version: "0.2"
tags:
  - context-set
  - retail
  - knowledge-catalog
x-kc-context-set-id: okf-retail-context-set
---

# Acme Retail Context Set (`okf-retail-context-set`)

Agents consulting this Knowledge Catalog Context Set must read entries in three progressive-disclosure tiers:

1. **Data Assets:** Inspect [Orders Asset](assets/orders.md) for primary keys and revenue grain.
2. **Domain Concepts:** Load [Gross Margin Concept](documents/concepts/gross-margin.md) for the certified four-component COGS formula.
3. **Operational Learnings:** Check [COGS LEFT JOIN Trap](learnings/cogs_left_join_trap.md) before writing or auditing margin SQL.

Manifest metadata lives in read-only `catalog.yaml`, and cross-entry edges are recorded in `_links.yaml`.
