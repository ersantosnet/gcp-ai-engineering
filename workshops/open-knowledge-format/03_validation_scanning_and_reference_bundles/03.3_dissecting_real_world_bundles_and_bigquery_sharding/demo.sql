-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3: Reference Bundle GoogleSQL Patterns (`acme_retail`, `ga4`, `crypto_bitcoin`, `stackoverflow`)
-- Note: Running live queries against `bigquery-public-data.*` bills scan bytes strictly to the caller's project.

-- 1. Acme Retail: 4-Component COGS Gross Margin
-- Uses inner JOIN for `products` (`product_cost`) and LEFT JOINs for `fulfillment_costs`,
-- `shipping_costs`, and `payment_fees` so optional operational charges are deducted without dropping orders.
WITH completed_orders AS (
  SELECT
    o.order_id,
    o.net_revenue
  FROM okf_workshop.orders AS o
  WHERE o.order_status = 'COMPLETED'
    AND o.order_date BETWEEN @start_date AND @end_date
),
product_cogs AS (
  SELECT
    ol.order_id,
    SUM(ol.quantity * p.cost) AS product_cost
  FROM okf_workshop.order_lines AS ol
  JOIN okf_workshop.products AS p
    ON ol.product_id = p.product_id
  GROUP BY ol.order_id
),
fulfillment_cogs AS (
  SELECT
    fc.order_id,
    SUM(fc.allocated_cost) AS fulfillment_cost
  FROM okf_workshop.fulfillment_costs AS fc
  GROUP BY fc.order_id
),
shipping_cogs AS (
  SELECT
    sc.order_id,
    SUM(sc.shipping_cost) AS shipping_cost
  FROM okf_workshop.shipping_costs AS sc
  GROUP BY sc.order_id
),
payment_cogs AS (
  SELECT
    pf.order_id,
    SUM(pf.fee_amount) AS payment_fee
  FROM okf_workshop.payment_fees AS pf
  GROUP BY pf.order_id
)
SELECT
  ROUND(SUM(co.net_revenue), 2) AS revenue,
  ROUND(SUM(pc.product_cost), 2) AS product_cost,
  ROUND(COALESCE(SUM(fc.fulfillment_cost), 0), 2) AS fulfillment_cost,
  ROUND(COALESCE(SUM(sc.shipping_cost), 0), 2) AS shipping_cost,
  ROUND(COALESCE(SUM(pf.payment_fee), 0), 2) AS payment_fee,
  ROUND(
    SAFE_DIVIDE(
      SUM(co.net_revenue)
      - SUM(pc.product_cost)
      - COALESCE(SUM(fc.fulfillment_cost), 0)
      - COALESCE(SUM(sc.shipping_cost), 0)
      - COALESCE(SUM(pf.payment_fee), 0),
      SUM(co.net_revenue)
    ),
    4
  ) AS gross_margin_pct
FROM completed_orders AS co
JOIN product_cogs AS pc
  ON co.order_id = pc.order_id
LEFT JOIN fulfillment_cogs AS fc
  ON co.order_id = fc.order_id
LEFT JOIN shipping_cogs AS sc
  ON co.order_id = sc.order_id
LEFT JOIN payment_cogs AS pf
  ON co.order_id = pf.order_id;

-- 2. GA4 Obfuscated Sample E-Commerce: Date-Shard Pruning & UNNEST(event_params)
-- Prunes daily `events_*` shards with `_TABLE_SUFFIX` and aggregates DISTINCT `user_pseudo_id`
-- across `CROSS JOIN T.event_params` to avoid row-multiplication inflation.
SELECT
  T.event_date,
  COUNT(DISTINCT T.user_pseudo_id) AS n_day_active_users,
  COUNTIF(T.event_name = 'purchase') AS purchase_param_rows
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS T
CROSS JOIN T.event_params AS ep
WHERE T._TABLE_SUFFIX BETWEEN '20210101' AND '20210107'
  AND (
    (ep.key = 'engagement_time_msec' AND ep.value.int_value > 0)
    OR T.event_name = 'first_visit'
  )
GROUP BY T.event_date
ORDER BY T.event_date;

-- 3. Crypto Bitcoin: Satoshi-to-BTC Conversion (1e8) & BIP-0030 Composite Key
-- Converts integer Satoshis via `/ 100000000.0` and keys on `(block_number, transaction_hash)`
-- to prevent duplicate-join fanout on historical BIP-0030 coinbase transactions.
SELECT
  o.block_number,
  o.transaction_hash,
  COUNT(*) AS output_count,
  ROUND(SUM(o.value) / 100000000.0, 8) AS total_btc
FROM `bigquery-public-data.crypto_bitcoin.outputs` AS o
WHERE o.block_number IN (91722, 91880, 91812, 91842)
GROUP BY o.block_number, o.transaction_hash
ORDER BY o.block_number, o.transaction_hash;

-- 4. Stack Overflow Static Archive (2022-11-25): Pipe-Delimited Tags (`|`)
-- Splits pipe-delimited `tags` via `UNNEST(SPLIT(tags, '|'))` rather than angle-bracket matching
-- and explicitly respects the 2022-11-25 static archive boundary.
SELECT
  EXTRACT(YEAR FROM q.creation_date) AS ask_year,
  COUNT(*) AS python_sql_questions,
  COUNTIF(q.accepted_answer_id IS NOT NULL) AS answered_questions
FROM `bigquery-public-data.stackoverflow.posts_questions` AS q
WHERE q.creation_date <= TIMESTAMP('2022-11-25 23:59:59+00')
  AND 'python' IN UNNEST(SPLIT(q.tags, '|'))
  AND 'sql' IN UNNEST(SPLIT(q.tags, '|'))
GROUP BY ask_year
ORDER BY ask_year DESC
LIMIT 5;
