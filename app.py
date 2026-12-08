"""See every bill line, what each checker says, and why.

Run: streamlit run app.py
"""
import json
from pathlib import Path

import streamlit as st

from detect import BILLS, expected_total, naive, rules

st.set_page_config(page_title="False Alarm", layout="wide")
st.title("False Alarm: would you accuse this supplier?")
st.caption("158 bill lines with known answers. Compare the naive check with the full contract rules.")

results = Path(__file__).resolve().parent / "results" / "evaluate.json"
claude = {}
if results.exists():
    claude = json.loads(results.read_text()).get("part2", {}).get("verdicts", {})

bill_id = st.selectbox("Bill", [f"{b['bill_id']} · {b['supplier']} · {b['date']}" for b in BILLS]).split(" · ")[0]
bill = next(b for b in BILLS if b["bill_id"] == bill_id)
rows = []
for l in bill["lines"]:
    r = rules(l, bill)
    rows.append({
        "line": l["line_id"], "item": l["sku"], "qty": f"{l['qty']} {l['uom']}",
        "unit $": l["unit_price"], "billed $": l["line_total"], "contract $": expected_total(l, bill),
        "naive": "FLAG" if naive(l, bill)["flag"] else "", "rules": "FLAG" if r["flag"] else "",
        "claude": claude.get(l["line_id"], {}).get("verdict", ""),
        "truth": "overcharge" if l["truth"] == "over" else "legit", "case": l["kind"],
    })
st.dataframe(rows, use_container_width=True, hide_index=True)
st.markdown(f"**Contract:** `data/contracts/{bill['supplier']}.md`")
st.code((Path(__file__).resolve().parent / "data" / "contracts" / f"{bill['supplier']}.md").read_text(), language="markdown")
