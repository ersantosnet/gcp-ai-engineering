-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.4 Exercise [LIVE-CORE]: Build a privacy-preserving projection over synthetic
-- `lakehouse_silver.customers` (`*.example.com` emails only) with masked email and SHA256 token.
--
-- TODO:
--   1. Replace cleartext `synthetic_email` with a domain-preserving masked value (`***@domain`).
--   2. Add a deterministic `email_sha256_hex` column using `TO_HEX(SHA256(LOWER(TRIM(synthetic_email))))`.
--   3. Mask `display_name` to keep only the first 4 characters followed by `****` (FIRST_FOUR pattern).

SELECT
  customer_id,
  region,
  tier,
  display_name,
  synthetic_email
FROM `${PROJECT_ID}.lakehouse_silver.customers`
ORDER BY customer_id
LIMIT 20;
