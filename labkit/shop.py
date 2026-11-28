"""Data access for Little Pika Gear Co., the fictional shop every lab uses.

These functions are the real implementations behind the tools in labs 02 to 06.
They read two small JSON files in labkit/data and never touch the network.
Every function returns a plain dict, so a lab can hand the result to Claude
with json.dumps() and nothing else.
"""

from __future__ import annotations

import json
from datetime import date
from functools import cache
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"


@cache
def _orders_file() -> dict:
    return json.loads((DATA_DIR / "orders.json").read_text())


@cache
def _products_file() -> dict:
    return json.loads((DATA_DIR / "products.json").read_text())


def shop_name() -> str:
    return _products_file()["shop"]


def shop_today() -> date:
    """The shop's fixed clock. Labs use this instead of date.today() so results never drift."""
    return date.fromisoformat(_orders_file()["shop_today"])


def lookup_order(order_id: str) -> dict:
    """Return one order with product names filled in, or {"error": ...} if it does not exist."""
    wanted = order_id.strip().upper()
    for order in _orders_file()["orders"]:
        if order["order_id"] == wanted:
            products = {p["sku"]: p for p in _products_file()["products"]}
            items = [
                {**item, "name": products[item["sku"]]["name"], "price_usd": products[item["sku"]]["price_usd"]}
                for item in order["items"]
            ]
            return {**order, "items": items}
    return {"error": f"No order with id {order_id!r}. Order ids look like PK-1001."}


def check_stock(sku: str) -> dict:
    """Return stock for one SKU, or {"error": ...} if the SKU is unknown."""
    wanted = sku.strip().upper()
    for product in _products_file()["products"]:
        if product["sku"] == wanted:
            result = {"sku": product["sku"], "name": product["name"], "in_stock": product["in_stock"]}
            if product["in_stock"] == 0 and "restock_date" in product:
                result["restock_date"] = product["restock_date"]
            return result
    # An error result should tell Claude what to try next, so it can recover instead of guessing.
    known = "; ".join(f"{p['sku']} = {p['name']}" for p in _products_file()["products"])
    return {"error": f"No product with SKU {sku!r}. Valid SKUs: {known}."}


def list_products() -> list[dict]:
    return list(_products_file()["products"])


def find_products(query: str) -> dict:
    """Return the products whose SKU or name contains every word of `query` (case-insensitive).

    Backs the find_products tool in the memory lab, so Claude can get from
    "Scree boots, US 10 wide" to a SKU without guessing one.
    """
    words = [w for w in query.lower().replace(",", " ").split() if w]
    matches = [
        {"sku": p["sku"], "name": p["name"], "price_usd": p["price_usd"]}
        for p in _products_file()["products"]
        if all(w in f"{p['sku']} {p['name']}".lower() for w in words)
    ]
    return {"query": query, "matches": matches}


def customer(customer_id: str) -> dict:
    for c in _orders_file()["customers"]:
        if c["customer_id"] == customer_id.strip().upper():
            return dict(c)
    return {"error": f"No customer with id {customer_id!r}."}


def return_eligibility(order_id: str, sku: str) -> dict:
    """Apply the shop's return rules to one item. This is the ground truth lab 06's skill must match.

    Rules: the order must be delivered, the item must not be final sale, it must be
    unused, and today must be within return_window_days of delivery.
    """
    order = lookup_order(order_id)
    if "error" in order:
        return order
    item = next((i for i in order["items"] if i["sku"] == sku.strip().upper()), None)
    if item is None:
        return {"error": f"Order {order['order_id']} has no item with SKU {sku!r}."}
    product = next(p for p in _products_file()["products"] if p["sku"] == item["sku"])
    window = _orders_file()["return_window_days"]
    reasons: list[str] = []
    if order["status"] != "delivered":
        reasons.append(f"order status is {order['status']}, not delivered")
    else:
        days = (shop_today() - date.fromisoformat(order["delivered"])).days
        if days > window:
            reasons.append(f"delivered {days} days ago, past the {window}-day window")
    if product["final_sale"]:
        reasons.append("item is final sale")
    if item["condition"] != "unused":
        reasons.append(f"item condition is {item['condition']}")
    return {"order_id": order["order_id"], "sku": item["sku"], "eligible": not reasons, "reasons": reasons}
