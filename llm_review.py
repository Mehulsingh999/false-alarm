"""Claude as a second reader: give it the contract text and one bill line.

It returns a structured verdict (forced tool call), so the output is always
parseable: overcharge, ok, or unsure. "unsure" goes to a person, not to the
supplier.
"""
from pathlib import Path

import anthropic

from key import get_key

MODEL = "claude-haiku-4-5"
PRICE_IN, PRICE_OUT = 1.00, 5.00  # USD per million tokens
CONTRACTS = Path(__file__).resolve().parent / "data" / "contracts"

SYSTEM = """You check supplier invoice lines against the store's contract before the store
accuses the supplier of overcharging. A false accusation damages the relationship, so:
- Work out what the line should cost under the contract: effective dates, price locks,
  volume prices, case vs unit pricing, rounding, and allowed surcharges.
- verdict "overcharge" only if the billed total is clearly higher than the contract allows.
- verdict "ok" if the contract explains the price.
- verdict "unsure" if you cannot tell from the contract. A person will review it."""

TOOL = {
    "name": "record_verdict",
    "description": "Record the verdict for one invoice line.",
    "input_schema": {
        "type": "object",
        "properties": {
            "expected_line_total": {"type": "number", "description": "What the line should cost under the contract, in USD."},
            "verdict": {"type": "string", "enum": ["overcharge", "ok", "unsure"]},
            "reason": {"type": "string", "description": "One sentence, citing the contract term used."},
        },
        "required": ["expected_line_total", "verdict", "reason"],
    },
}

_client = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=get_key(verbose=False))
    return _client


def describe(line: dict) -> str:
    return (f"{line['sku']} | qty {line['qty']} {line['uom']} | unit price ${line['unit_price']:.2f} "
            f"| line total ${line['line_total']:.2f}")


def review(line: dict, bill: dict) -> dict:
    contract = (CONTRACTS / f"{bill['supplier']}.md").read_text(encoding="utf-8")
    invoice = "\n".join(f"- {describe(l)}" for l in bill["lines"])
    prompt = (f"<contract>\n{contract}</contract>\n\n"
              f"<invoice date=\"{bill['date']}\">\n{invoice}\n</invoice>\n\n"
              f"Check this line: {describe(line)}")
    resp = client().messages.create(
        model=MODEL, max_tokens=300, system=SYSTEM, tools=[TOOL],
        tool_choice={"type": "tool", "name": "record_verdict"},
        messages=[{"role": "user", "content": prompt}],
    )
    out = next(b.input for b in resp.content if b.type == "tool_use")
    out["cost"] = (resp.usage.input_tokens * PRICE_IN + resp.usage.output_tokens * PRICE_OUT) / 1e6
    out["tokens_in"] = resp.usage.input_tokens
    return out
