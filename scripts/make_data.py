"""Generate supplier terms, contract text and 150+ bill lines with known answers.

Every line is labelled: a real overcharge (and how much) or legitimate.
The legitimate lines are the tricky ones a store owner would also double-check:
a price increase that was announced properly, a volume discount, a case vs
single price, an allowed fuel surcharge, a price shown rounded on the invoice.

Run: python scripts/make_data.py
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SEED = 14

TERMS = {
    "brightvale": {
        "name": "Brightvale Foods",
        "fuel_surcharge_pct": None,
        "items": {
            "BV-4471": {"name": "Extra virgin olive oil 3 L", "case_size": 4,
                        "prices": [["2026-01-15", 18.40], ["2026-09-01", 19.20]],
                        "lock": {"price": 18.40, "until": "2026-12-31"}},
            "BV-2210": {"name": "Canned tomatoes 28 oz", "case_size": 12,
                        "prices": [["2026-01-15", 1.15]], "tier": {"min_qty": 48, "price": 0.99}},
            "BV-3302": {"name": "Long-grain rice 25 lb", "case_size": 1,
                        "prices": [["2026-01-15", 21.50], ["2026-10-01", 22.75]]},
            "BV-5150": {"name": "Penne pasta 1 lb", "case_size": 20,
                        "prices": [["2026-01-15", 1.495]]},
            "BV-6001": {"name": "Marinara sauce 24 oz", "case_size": 12,
                        "prices": [["2026-01-15", 2.35]]},
        },
    },
    "northwind": {
        "name": "Northwind Paper Co.",
        "fuel_surcharge_pct": 3.0,
        "items": {
            "NW-100": {"name": "Paper bags, 500 ct", "case_size": 1, "prices": [["2026-02-01", 32.00]]},
            "NW-220": {"name": "Receipt rolls", "case_size": 50,
                       "prices": [["2026-02-01", 0.85]], "tier": {"min_qty": 200, "price": 0.78}},
            "NW-310": {"name": "16 oz cups, 1000 ct", "case_size": 1,
                       "prices": [["2026-02-01", 54.00], ["2026-09-15", 57.50]]},
            "NW-405": {"name": "Napkins, 500 pack", "case_size": 6, "prices": [["2026-02-01", 6.995]]},
        },
    },
    "harbor": {
        "name": "Harbor Beverage Distributors",
        "fuel_surcharge_pct": None,
        "items": {
            "HB-1001": {"name": "Cola 12-pack", "case_size": 2, "prices": [["2026-04-01", 5.60]]},
            "HB-2005": {"name": "Spring water 24-pack", "case_size": 1,
                        "prices": [["2026-04-01", 4.25]], "tier": {"min_qty": 30, "price": 3.95}},
            "HB-3300": {"name": "Energy drink 4-pack", "case_size": 6,
                        "prices": [["2026-04-01", 7.10], ["2026-10-15", 7.45]]},
            "HB-4410": {"name": "Orange juice 12 oz", "case_size": 24, "prices": [["2026-04-01", 1.245]]},
        },
    },
}

NOTICE_DAYS = {"brightvale": 60, "northwind": 30, "harbor": 30}


def money(x: float) -> str:
    return f"{x:.3f}" if round(x, 2) != x else f"{x:.2f}"


BILL_DAYS = {
    "brightvale": ["2026-06-05", "2026-06-26", "2026-07-17", "2026-08-07", "2026-08-28",
                   "2026-09-20", "2026-10-09", "2026-10-30", "2026-11-13", "2026-11-27"],
    "northwind": ["2026-06-03", "2026-06-24", "2026-07-15", "2026-08-05", "2026-08-26",
                  "2026-09-05", "2026-09-23", "2026-10-14", "2026-11-04", "2026-11-25"],
    "harbor": ["2026-06-10", "2026-07-01", "2026-07-22", "2026-08-12", "2026-09-02",
               "2026-09-23", "2026-10-03", "2026-10-21", "2026-11-11", "2026-11-24"],
}


def contract_text(key: str, t: dict) -> str:
    lines = [f"# {t['name']}: price schedule and billing terms", ""]
    lines.append("## Prices")
    for sku, it in t["items"].items():
        base = f"- {sku} {it['name']}: ${money(it['prices'][0][1])} per unit"
        if it["case_size"] > 1:
            base += f" (sold as single units or cases of {it['case_size']}; a case is billed at {it['case_size']}x the unit price)"
        lines.append(base)
        for eff, price in it["prices"][1:]:
            lines.append(f"  - Price change: ${price:.2f} per unit effective {eff}. Written notice was given {NOTICE_DAYS[key]} days before.")
        if "tier" in it:
            lines.append(f"  - Volume price: ${it['tier']['price']:.2f} per unit when {it['tier']['min_qty']} or more units are on one invoice line.")
        if "lock" in it:
            lines.append(f"  - Price lock: ${it['lock']['price']:.2f} per unit through {it['lock']['until']}, regardless of list price changes.")
    lines += ["", "## Billing",
              "- Line totals are computed from the contract unit price and rounded to the nearest cent. "
              "Invoices may show unit prices rounded to two decimals.",
              "- A price change applies only to invoices dated on or after its effective date."]
    if t["fuel_surcharge_pct"]:
        lines.append(f"- Fuel surcharge: up to {t['fuel_surcharge_pct']:.0f}% of the invoice subtotal, shown as a separate line.")
    else:
        lines.append("- No fuel or delivery surcharges may be added to invoices.")
    return "\n".join(lines) + "\n"


def price_on(it: dict, day: str) -> float:
    price = it["prices"][0][1]
    for eff, p in it["prices"]:
        if day >= eff:
            price = p
    if "lock" in it and day <= it["lock"]["until"]:
        price = it["lock"]["price"]
    return price


def cents(x: float) -> float:
    """Round half up to the cent, the way invoices do."""
    from decimal import ROUND_HALF_UP, Decimal
    return float(Decimal(str(round(x, 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def line(sku, qty, unit_price, uom, total, truth, kind, over=0.0):
    return {"sku": sku, "qty": qty, "uom": uom, "unit_price": cents(unit_price),
            "line_total": cents(total), "truth": truth, "kind": kind, "overcharge": cents(over)}


def main():
    rng = random.Random(SEED)
    DATA.mkdir(exist_ok=True)
    (DATA / "terms.json").write_text(json.dumps(TERMS, indent=2))
    for key, t in TERMS.items():
        (DATA / "contracts" / f"{key}.md").write_text(contract_text(key, t))

    def rand_day(supplier, after="2026-01-01", before="2026-12-31"):
        """Bills come on a supplier's delivery days, so lines share bills."""
        return rng.choice([d for d in BILL_DAYS[supplier] if after <= d <= before])

    items = [(s, k, it) for s, t in TERMS.items() for k, it in t["items"].items()]
    pick = lambda cond: rng.choice([x for x in items if cond(x[2])])
    plan = []  # (supplier, day, line)

    def add(supplier, day, ln):
        plan.append((supplier, day, ln))

    # ---------- legitimate lines ----------
    for _ in range(80):  # clean, single units, current price
        s, k, it = pick(lambda it: True)
        day = rand_day(s)
        qty = rng.randint(2, 20)
        if "tier" in it:
            qty = min(qty, it["tier"]["min_qty"] - 1)
        p = price_on(it, day)
        kind = "clean"
        if p != it["prices"][0][1] and "lock" not in it:
            kind = "announced_increase"       # billed after a properly announced price change
        elif round(p, 2) != p:
            kind = "rounding"                 # 3-decimal price shown rounded on the invoice
        add(s, day, line(k, qty, p, "unit", qty * p, "ok", kind))
    for _ in range(10):  # announced price increase, billed after it took effect
        s, k, it = pick(lambda it: len(it["prices"]) > 1 and "lock" not in it)
        day = rand_day(s, after=it["prices"][1][0])
        qty = rng.randint(2, 12)
        p = price_on(it, day)
        add(s, day, line(k, qty, p, "unit", qty * p, "ok", "announced_increase"))
    for _ in range(8):  # billed by the case
        s, k, it = pick(lambda it: it["case_size"] > 1 and "tier" not in it)
        day = rand_day(s)
        cases = rng.randint(1, 4)
        p = price_on(it, day) * it["case_size"]
        add(s, day, line(k, cases, p, "case", cases * p, "ok", "case_pricing"))
    for _ in range(8):  # 3-decimal contract price shown rounded on the invoice
        s, k, it = pick(lambda it: round(it["prices"][0][1], 2) != it["prices"][0][1])
        day = rand_day(s)
        qty = rng.randint(3, 30)
        p = price_on(it, day)
        add(s, day, line(k, qty, p, "unit", qty * p, "ok", "rounding"))
    for _ in range(6):  # volume price applied correctly
        s, k, it = pick(lambda it: "tier" in it)
        day = rand_day(s)
        qty = it["tier"]["min_qty"] + rng.randint(0, 40)
        p = it["tier"]["price"]
        add(s, day, line(k, qty, p, "unit", qty * p, "ok", "volume_price"))
    for _ in range(5):  # locked price honoured while list price went up
        s, k, it = pick(lambda it: "lock" in it)
        day = rand_day(s, after=it["prices"][1][0])
        qty = rng.randint(2, 10)
        p = it["lock"]["price"]
        add(s, day, line(k, qty, p, "unit", qty * p, "ok", "price_lock_honoured"))

    # ---------- real overcharges ----------
    for _ in range(10):  # plain overcharge, small to large
        s, k, it = pick(lambda it: "tier" not in it)
        day = rand_day(s)
        qty = rng.randint(2, 20)
        p = price_on(it, day)
        bump = rng.choice([0.10, 0.25, 0.40, 0.75, 1.20, 2.00, 3.50])
        add(s, day, line(k, qty, p + bump, "unit", qty * (p + bump), "over", "plain_overcharge", qty * bump))
    for _ in range(3):  # tiny overcharge: 2 cents a unit
        s, k, it = pick(lambda it: "tier" not in it)
        day = rand_day(s)
        qty = rng.randint(10, 30)
        p = price_on(it, day)
        add(s, day, line(k, qty, p + 0.02, "unit", qty * (p + 0.02), "over", "tiny_overcharge", qty * 0.02))
    for _ in range(5):  # new price billed before it took effect
        s, k, it = pick(lambda it: len(it["prices"]) > 1 and "lock" not in it)
        eff = date.fromisoformat(it["prices"][1][0])
        day = rand_day(s, after=str(eff - timedelta(days=25)), before=str(eff - timedelta(days=1)))
        qty = rng.randint(2, 12)
        old, new = price_on(it, day), it["prices"][1][1]
        add(s, day, line(k, qty, new, "unit", qty * new, "over", "increase_too_early", qty * (new - old)))
    for _ in range(5):  # locked price ignored
        s, k, it = pick(lambda it: "lock" in it)
        day = rand_day(s, after=it["prices"][1][0])
        qty = rng.randint(2, 10)
        lp, new = it["lock"]["price"], it["prices"][1][1]
        add(s, day, line(k, qty, new, "unit", qty * new, "over", "price_lock_ignored", qty * (new - lp)))
    for _ in range(5):  # volume price not applied
        s, k, it = pick(lambda it: "tier" in it)
        day = rand_day(s)
        qty = it["tier"]["min_qty"] + rng.randint(0, 40)
        base, tier = price_on(it, day), it["tier"]["price"]
        add(s, day, line(k, qty, base, "unit", qty * base, "over", "volume_price_missing", qty * (base - tier)))
    for _ in range(4):  # unit price right, line total inflated
        s, k, it = pick(lambda it: "tier" not in it)
        day = rand_day(s)
        qty = rng.randint(3, 15)
        p = price_on(it, day)
        extra = round(p * rng.choice([1, 2]), 2)
        add(s, day, line(k, qty, p, "unit", qty * p + extra, "over", "line_math", extra))

    # group into bills: same supplier, same day
    rng.shuffle(plan)
    bills = {}
    for s, day, ln in plan:
        bills.setdefault((s, day), []).append(ln)
    out = []
    for n, ((s, day), lines) in enumerate(sorted(bills.items(), key=lambda kv: kv[0][1]), start=1):
        out.append({"bill_id": f"B{n:03d}", "supplier": s, "date": day, "lines": lines})

    # fuel surcharge lines on some Northwind bills: 6 allowed, 3 too high
    nw = [b for b in out if b["supplier"] == "northwind"]
    rng.shuffle(nw)
    for i, b in enumerate(nw[:9]):
        subtotal = sum(l["line_total"] for l in b["lines"])
        if i < 6:
            pct, truth, kind, over = rng.choice([2.0, 2.5, 3.0]), "ok", "fuel_surcharge_allowed", 0.0
        else:
            pct, truth, kind = rng.choice([4.0, 5.0]), "over", "fuel_surcharge_too_high"
            over = subtotal * (pct - 3.0) / 100
        amt = cents(subtotal * pct / 100)
        b["lines"].append({"sku": "FUEL", "qty": 1, "uom": "charge", "unit_price": amt, "line_total": amt,
                           "truth": truth, "kind": kind, "overcharge": cents(over)})
    for b in out:
        for i, l in enumerate(b["lines"], start=1):
            l["line_id"] = f"{b['bill_id']}-{i}"
    (DATA / "bills.json").write_text(json.dumps(out, indent=1))
    lines = [l for b in out for l in b["lines"]]
    print(f"{len(out)} bills, {len(lines)} lines: "
          f"{sum(l['truth'] == 'over' for l in lines)} real overcharges, {sum(l['truth'] == 'ok' for l in lines)} legitimate")


if __name__ == "__main__":
    main()
