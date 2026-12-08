"""Two ways to decide whether a bill line is an overcharge.

naive: compare the billed unit price with the price on file (the first price in
       the agreement). What most people build first.
rules: work out what the line should cost under the contract (effective dates,
       price locks, volume prices, case vs unit, rounding, allowed surcharges)
       and flag it only if the billed total is higher by more than a tolerance.
"""
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TERMS = json.loads((ROOT / "data" / "terms.json").read_text(encoding="utf-8"))
BILLS = json.loads((ROOT / "data" / "bills.json").read_text(encoding="utf-8"))


def cents(x: float) -> float:
    return float(Decimal(str(round(x, 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def price_on(item: dict, day: str) -> float:
    price = item["prices"][0][1]
    for effective, p in item["prices"]:
        if day >= effective:
            price = p
    lock = item.get("lock")
    if lock and day <= lock["until"]:
        price = lock["price"]
    return price


def naive(line: dict, bill: dict) -> dict:
    item = TERMS[bill["supplier"]]["items"].get(line["sku"])
    if item is None:
        return {"flag": True, "reason": "charge not in the price list"}
    on_file = item["prices"][0][1]
    return {"flag": line["unit_price"] > on_file + 1e-9, "reason": f"price on file ${on_file}"}


def expected_total(line: dict, bill: dict) -> float:
    terms = TERMS[bill["supplier"]]
    if line["sku"] == "FUEL":
        pct = terms["fuel_surcharge_pct"] or 0.0
        subtotal = sum(l["line_total"] for l in bill["lines"] if l["sku"] != "FUEL")
        return cents(subtotal * pct / 100)
    item = terms["items"][line["sku"]]
    unit = price_on(item, bill["date"])
    tier = item.get("tier")
    if tier and line["uom"] == "unit" and line["qty"] >= tier["min_qty"]:
        unit = min(unit, tier["price"])
    if line["uom"] == "case":
        unit *= item["case_size"]
    return cents(line["qty"] * unit)


def rules(line: dict, bill: dict, tolerance: float = 0.0) -> dict:
    expected = expected_total(line, bill)
    over = cents(line["line_total"] - expected)
    return {"flag": over > max(tolerance, 0.005), "expected": expected, "over": over}


def all_lines():
    for bill in BILLS:
        for line in bill["lines"]:
            yield bill, line
