# TheLook E-Commerce Return and Refund Policy

**Effective Date:** 2026-01-01 | **Policy ID:** `TL-RET-2026` | **Owner:** Customer Operations

## 1. Standard Return Window
- Unworn items with original tags attached are eligible for a full refund within **30 calendar days** of delivery.
- Seasonal clearance items (`Accessories`, `Socks`, `Intimates`) are final sale after **14 calendar days** unless defective.
- Free return shipping applies to orders delivered inside the United States with a subtotal of **\$75.00 or more**.

## 2. Supervisor Approval Threshold
- Automated refund tools may approve standard returns strictly below **\$500.00**.
- Any refund request at or above **\$500.00** requires explicit human supervisor confirmation via structured payload approval (including `order_id`, `refund_amount_usd`, and `reason_code`) before issuing a credit.
- Bulk returns covering more than **5 order items** in a single request must be routed to the Loss Prevention queue.

## 3. Restocking and Condition Rules
- Unworn items returned in original packaging incur a **\$0.00** restocking fee.
- Opened outerwear or footwear missing original packaging incurs a **10%** inspection restocking fee, waived for VIP Platinum members.
- Defective or damaged-in-transit items qualify for immediate replacement or full refund without restocking fees once photo evidence passes Model Armor `ByteDataItem` screening (`<= 4 MB`).
