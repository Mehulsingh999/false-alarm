import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from detect import all_lines, cents, naive, price_on, rules, TERMS


def test_rules_match_every_label():
    for bill, line in all_lines():
        assert rules(line, bill)["flag"] == (line["truth"] == "over"), line["line_id"]


def test_price_lock_beats_list_price():
    oil = TERMS["brightvale"]["items"]["BV-4471"]
    assert price_on(oil, "2026-10-01") == 18.40
    assert price_on(oil, "2027-01-02") == 19.20


def test_rounding_half_up():
    assert cents(1.495 * 1) == 1.50
    assert cents(0.125) == 0.13


def test_naive_flags_unknown_charges():
    bill = {"supplier": "northwind", "date": "2026-07-01", "lines": []}
    assert naive({"sku": "FUEL", "unit_price": 1.0}, bill)["flag"]
