---
type: Metric
title: Gross Margin (Apache Ossie Paired Concept)
description: OKF v0.3 two-stage semantic model pairing binding Acme Retail gross margin to a pinned Apache Ossie 0.1.1 YAML model via SHA-256.
tags:
  - finance
  - margin
  - ossie
  - semantic-layer
status: stable
stale_after: "2027-12-31"
generated:
  by: okf-enricher/0.3
  at: "2026-11-20T10:00:00Z"
verified:
  - by: human:finance-controller
    at: "2026-11-20T14:30:00Z"
sources:
  - id: ossie-model
    resource: acme_retail.ossie.yaml
    title: Acme Retail Apache Ossie 0.1.1 Semantic Model
    author: team:finance-ops
    last_modified: "2026-11-20"
semantic_model: acme_retail.ossie.yaml
semantic_model_version: "sha256:c381277756c4998c7c826d908a5b5cae9cb00c89c1bf2dbc33da2f0b3b308a5c"
metric: gross_margin
dimensions:
  - order_date
  - channel
  - region
default_time_dimension: order_date
---

# Gross Margin (Apache Ossie `0.1.1` Paired Concept)

This OKF v0.3 concept demonstrates additive **Stage 1** and **Stage 2** pairing with the synthetic Apache Ossie (`0.1.1`) semantic model in [acme_retail.ossie.yaml](acme_retail.ossie.yaml#metric:gross_margin)[^ossie-model].

## Two-Stage Pairing Contract

1. **Stage 1 (Integrity Binding):** `semantic_model` points to `acme_retail.ossie.yaml` and `semantic_model_version` pins its exact `sha256:` content digest, verified in constant time via `hmac.compare_digest` inside `okf_lab.attestation.verify_ossie_model_hash()`.
2. **Stage 2 (Bounded Query Surface):** Rather than writing free-form SQL, agents select strictly from the declared `metric` (`gross_margin`), approved `dimensions` (`order_date`, `channel`, `region`), and `default_time_dimension` (`order_date`).

[^ossie-model]: Content-addressed against `acme_retail.ossie.yaml` (`ossie_version: "0.1.1"`, `2026-11-20`).
