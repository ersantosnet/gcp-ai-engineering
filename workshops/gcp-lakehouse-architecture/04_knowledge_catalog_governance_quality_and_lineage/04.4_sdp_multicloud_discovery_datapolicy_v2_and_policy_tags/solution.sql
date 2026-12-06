-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.4 Solution [LIVE-CORE]: Privacy-preserving masked projection combining
-- EMAIL_MASK domain retention, FIRST_FOUR masking, and deterministic SHA256 join keys.

SELECT
  customer_id,
  region,
  tier,
  CONCAT(SUBSTR(display_name, 1, 4), '****') AS display_name_first_four,
  CASE
    WHEN synthetic_email IS NULL THEN NULL
    WHEN STRPOS(synthetic_email, '@') > 1 THEN CONCAT('***@', SPLIT(synthetic_email, '@')[SAFE_OFFSET(1)])
    ELSE '***'
  END AS masked_email,
  TO_HEX(SHA256(LOWER(TRIM(synthetic_email)))) AS email_sha256_hex,
  synthetic_label
FROM `${PROJECT_ID}.lakehouse_silver.customers`
ORDER BY customer_id
LIMIT 50;
