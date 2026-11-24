# TheLook E-Commerce Return and Refund Policy

> **Document ID:** `TLK-POL-001` | **Effective:** 2026-01-01 | **Classification:** `INTERNAL` | **Applies To:** TheLook Online Apparel Retail (`bigquery-public-data.thelook_ecommerce`)

## 1. Standard Return Eligibility Window

- Customers may return unworn, unwashed items with original tags attached within **30 calendar days** of the recorded delivery date (`delivered_at` in `order_items`).
- Items marked with status `Shipped` or `Complete` inside the 30-day window qualify for automated return authorization unless excluded under Section 3.
- Return requests submitted between day 31 and day 45 are eligible for store credit only and cannot be refunded to the original payment method.

## 2. Refund Approval Thresholds

| Refund Amount Tier | Approval Authority | Verification Requirement | Refund Processing SLA |
| :--- | :--- | :--- | :--- |
| Up to \$150.00 | Automated self-service | Order status `Complete` or `Shipped`, within 30 days | 3 business days after carrier scan |
| \$150.01 to \$500.00 | Tier-1 Support Agent | Automated eligibility check plus return-reason code | 5 business days after warehouse receipt |
| Above \$500.00 | **Supervisor Approval Required** | Manual supervisor review (`supervisor_signoff = true`) before issuing refund | 5 business days after supervisor approval |

- Refunds exceeding **\$500** require explicit **supervisor approval** before any payment reversal is issued. Analyst and support agents must surface this threshold whenever summarizing high-value return orders.
- Split orders containing multiple `order_items` rows are evaluated using the cumulative refund subtotal for the `order_id`.

## 3. Final-Sale and Hygiene Exclusions

- Items in the **`Swim`** and **`Intimates`** product categories are **final sale** and non-returnable for hygiene reasons, except when the item arrives damaged or mis-shipped.
- Clearance merchandise discounted more than 60% below `retail_price` is eligible for size exchange only.

## 4. Exchange Shipping and Return-Rate Monitoring

- Size and color exchanges within the United States receive prepaid return labels at \$0.00 customer shipping cost.
- Standard return refunds for non-defective items deduct a flat \$6.95 return-shipping fee unless the customer selects store credit.
- Operations reviews any product category whose trailing 30-day return rate reaches or exceeds **10.0%** (`risk_flag = "WATCH_RETURNS"`), while categories below **10.0%** remain in `"HEALTHY"` status.

## 5. Agent Grounding Rules

When an AI analyst answers policy questions using Vertex AI Search or Cloud Storage dynamic instructions:

1. Cite the 30-day unworn return window and the **\$500 supervisor approval threshold** explicitly.
2. Flag `Swim` and `Intimates` as final-sale exclusions before recommending return workflows.
3. Never issue or promise refunds automatically; analyst agents are read-only advisors.
