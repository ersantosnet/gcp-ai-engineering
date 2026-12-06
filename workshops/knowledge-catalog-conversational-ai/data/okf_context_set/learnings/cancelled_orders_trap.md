---
title: Learning — Cancelled Orders & Duplicate Revenue Dump Trap
okf_version: "0.2"
kind: learning
source_signal: "@BqCA-feedback"
provenance: knowledge-studio-enrichment
stale_after: "2027-06-30"
verified: true
attestation: "retail-steward"
---

# Avoid `tmp_retail_revenue_dump_v2` and Unfiltered `status`

Ungrounded text-to-SQL runs selected `tmp_retail_revenue_dump_v2` because of the word `revenue` in its table name, inflating sales by ~33% from duplicated rows and ~20% from `Cancelled`/`Returned` orders. Always enforce `is_certified = true` and filter `status NOT IN ('Cancelled', 'Returned')`.
