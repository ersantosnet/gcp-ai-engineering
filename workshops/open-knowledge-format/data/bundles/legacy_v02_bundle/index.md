---
okf_version: "0.2"
title: Acme Retail Legacy OKF v0.2 Bundle
description: Legacy OKF v0.2 reference fixture demonstrating provenance blocks, boolean verified flags, and bundle-root related_paths prior to v0.3 upgrade.
license: "Apache-2.0"
---

# Acme Retail Legacy OKF v0.2 Bundle

This synthetic fixture represents a pre-v0.3 OKF bundle using `okf_version: "0.2"`, `provenance` blocks, boolean `verified: true` flags, and bundle-root `related_paths` frontmatter references.

## Contents

- [Orders](tables/orders.md) — Core retail order table definition.
- [Gross Margin](metrics/gross-margin.md) — Four-component COGS gross margin metric carrying `x-legacy-owner`.
