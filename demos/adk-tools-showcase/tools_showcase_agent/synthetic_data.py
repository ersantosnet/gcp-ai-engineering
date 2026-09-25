"""Synthetic E-Commerce Dataset for the Google ADK Tool Types Showcase.

Provides zero-setup, deterministic in-memory stores for:
1. `PRODUCTS`: 5 catalog SKUs across electronics, audio, and accessories.
2. `ORDERS`: 4 customer orders exercising auto-refund (<= $500), manager
   approval confirmation (> $500), warranty replacement evaluation, and
   promo code discounts.
3. `PROMO_CODES`: Promotional discount rules used by `OrderManagementToolset`.
4. `RETURN_POLICY_RULES`: Structured policy rules queried by the specialist
   `return_policy_specialist` (`AgentTool`).
"""

from __future__ import annotations

import copy
from typing import Any, Dict

_INITIAL_PRODUCTS: Dict[str, Dict[str, Any]] = {
    "SKU-LAPTOP-PRO": {
        "sku": "SKU-LAPTOP-PRO",
        "name": "PixelBook Ultra 16 Laptop",
        "category": "electronics",
        "price_usd": 1299.00,
        "stock": 12,
        "warranty_days": 365,
        "description": "16-inch OLED workstation laptop with 32GB RAM and 1TB NVMe SSD.",
    },
    "SKU-HEADPHONES-ANC": {
        "sku": "SKU-HEADPHONES-ANC",
        "name": "SonicWave Studio ANC Headphones",
        "category": "audio",
        "price_usd": 249.00,
        "stock": 34,
        "warranty_days": 180,
        "description": "Over-ear wireless headphones with adaptive active noise cancellation.",
    },
    "SKU-MONITOR-4K": {
        "sku": "SKU-MONITOR-4K",
        "name": "ProView 32-inch 4K OLED Monitor",
        "category": "electronics",
        "price_usd": 799.00,
        "stock": 8,
        "warranty_days": 365,
        "description": "Factory-calibrated 32-inch 4K UHD HDR1000 display with USB-C 90W PD.",
    },
    "SKU-MECH-KB": {
        "sku": "SKU-MECH-KB",
        "name": "KeyChronos Wireless Mechanical Keyboard",
        "category": "accessories",
        "price_usd": 149.00,
        "stock": 50,
        "warranty_days": 90,
        "description": "Hot-swappable tactile mechanical keyboard with tri-mode connectivity.",
    },
    "SKU-USB-DOCK": {
        "sku": "SKU-USB-DOCK",
        "name": "ThunderHub 12-in-1 USB-C Dock",
        "category": "accessories",
        "price_usd": 89.00,
        "stock": 0,
        "warranty_days": 90,
        "description": "Dual-4K HDMI and 2.5GbE Thunderbolt dock (currently out of stock).",
    },
}

_INITIAL_ORDERS: Dict[str, Dict[str, Any]] = {
    "ORD-9001": {
        "order_id": "ORD-9001",
        "customer_name": "Alice Rivera",
        "sku": "SKU-HEADPHONES-ANC",
        "item_name": "SonicWave Studio ANC Headphones",
        "amount_usd": 249.00,
        "days_since_delivery": 8,
        "status": "DELIVERED",
        "promo_applied": None,
        "refund_status": "NONE",
    },
    "ORD-9002": {
        "order_id": "ORD-9002",
        "customer_name": "Bob Chen",
        "sku": "SKU-LAPTOP-PRO",
        "item_name": "PixelBook Ultra 16 Laptop",
        "amount_usd": 1299.00,
        "days_since_delivery": 14,
        "status": "DELIVERED",
        "promo_applied": None,
        "refund_status": "NONE",
    },
    "ORD-9003": {
        "order_id": "ORD-9003",
        "customer_name": "Clara Oswald",
        "sku": "SKU-MONITOR-4K",
        "item_name": "ProView 32-inch 4K OLED Monitor",
        "amount_usd": 799.00,
        "days_since_delivery": 45,
        "status": "DELIVERED",
        "promo_applied": None,
        "refund_status": "NONE",
    },
    "ORD-9004": {
        "order_id": "ORD-9004",
        "customer_name": "David Kim",
        "sku": "SKU-MECH-KB",
        "item_name": "KeyChronos Wireless Mechanical Keyboard",
        "amount_usd": 149.00,
        "days_since_delivery": 0,
        "status": "PROCESSING",
        "promo_applied": None,
        "refund_status": "NONE",
    },
}

PROMO_CODES: Dict[str, Dict[str, Any]] = {
    "SAVE10": {
        "code": "SAVE10",
        "discount_pct": 10,
        "description": "10% standard customer appreciation discount.",
    },
    "VIP20": {
        "code": "VIP20",
        "discount_pct": 20,
        "description": "20% VIP loyalty discount on processing orders.",
    },
}

RETURN_POLICY_RULES: Dict[str, Any] = {
    "standard_return_window_days": 30,
    "auto_refund_threshold_usd": 500.00,
    "manager_approval_threshold_usd": 500.00,
    "defect_warranty_coverage": (
        "Orders past the 30-day return window are ineligible for a cash refund, "
        "but if the item is defective and within its SKU warranty_days (e.g. 365 days "
        "for electronics), the customer qualifies for a free warehouse replacement "
        "via dispatch_warehouse_replacement."
    ),
}

PRODUCTS: Dict[str, Dict[str, Any]] = copy.deepcopy(_INITIAL_PRODUCTS)
ORDERS: Dict[str, Dict[str, Any]] = copy.deepcopy(_INITIAL_ORDERS)


def reset_synthetic_data() -> None:
    """Resets in-memory `PRODUCTS` and `ORDERS` to their clean baseline."""
    PRODUCTS.clear()
    PRODUCTS.update(copy.deepcopy(_INITIAL_PRODUCTS))
    ORDERS.clear()
    ORDERS.update(copy.deepcopy(_INITIAL_ORDERS))
