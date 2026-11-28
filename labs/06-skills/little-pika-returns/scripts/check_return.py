#!/usr/bin/env python3
"""Decide whether items on a Little Pika Gear Co. order can be returned.

    python3 scripts/check_return.py PK-1001 TENT-2P-FERN     one item
    python3 scripts/check_return.py PK-1001                  every item on the order

Prints one JSON line per item:

    {"order_id": "PK-1001", "sku": "TENT-2P-FERN", "name": "Fernbrook 2-person tent", "eligible": true, "reasons": []}

The rules: the order must be delivered, the item must not be final sale, it must
be unused, and today must be within the return window counted from delivery.

Standard library only, because the container has no network and installs no
packages. The data is a snapshot in ../data. "Today" is the shop's fixed clock
in that snapshot, never the container's own date, so the answer does not drift.
"""

import json
import sys
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def check(order, sku, orders_file, products):
    """Apply the return rules to one item of one order."""
    item = next((i for i in order["items"] if i["sku"] == sku.strip().upper()), None)
    if item is None:
        return {"error": f"Order {order['order_id']} has no item with SKU {sku!r}."}
    product = products[item["sku"]]
    window = orders_file["return_window_days"]
    reasons = []
    if order["status"] != "delivered":
        reasons.append(f"order status is {order['status']}, not delivered")
    else:
        today = date.fromisoformat(orders_file["shop_today"])
        days = (today - date.fromisoformat(order["delivered"])).days
        if days > window:
            reasons.append(f"delivered {days} days ago, past the {window}-day window")
    if product["final_sale"]:
        reasons.append("item is final sale")
    if item["condition"] != "unused":
        reasons.append(f"item condition is {item['condition']}")
    return {
        "order_id": order["order_id"],
        "sku": item["sku"],
        "name": product["name"],
        "eligible": not reasons,
        "reasons": reasons,
    }


def main(argv):
    if not argv:
        print("usage: python3 scripts/check_return.py <order_id> [<sku> ...]", file=sys.stderr)
        return 2
    orders_file = load("orders.json")
    products = {p["sku"]: p for p in load("products.json")["products"]}
    order_id = argv[0]
    order = next((o for o in orders_file["orders"] if o["order_id"] == order_id.strip().upper()), None)
    if order is None:
        print(json.dumps({"error": f"No order with id {order_id!r}. Order ids look like PK-1001."}))
        return 1
    skus = argv[1:] or [item["sku"] for item in order["items"]]
    results = [check(order, sku, orders_file, products) for sku in skus]
    for result in results:
        print(json.dumps(result))
    return 1 if any("error" in result for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
