---
okf_version: "0.3"
title: Acme Retail Analytics Knowledge Bundle
description: Portable OKF v0.3 reference bundle for Acme Retail orders, revenue, 4-component COGS gross margin, policies, and attested BigQuery computations.
license: "Apache-2.0"
---

# Acme Retail Analytics Knowledge Bundle

This bundle holds the canonical business definitions, BigQuery schemas, governance policies, and attested computation contracts for Acme Retail analytics.

## Directory Guide

- [Tables](tables/index.md) — Core BigQuery warehouse tables and schema contracts.
- [Metrics](metrics/index.md) — Certified KPIs, 4-component COGS gross margin, and deprecated legacy definitions.
- [Computations](computations/index.md) — Deterministic `Attested Computation` contracts backed by parameterized BigQuery SQL.
- [Policies](policies/index.md) — Accounting and reporting standards governing revenue and margin definitions.
- [Skills](skills/index.md) — Executor runbooks describing safe parameterized execution on BigQuery.
- [Attesters](attesters/index.md) — Consumer-side deterministic verification scripts (`sql_equality.py`).
- [Change Log](log.md) — Chronological audit trail of bundle updates and deprecations.
- [Bundle Notes](README.md) — Human-oriented contributor guide (non-concept file).
