"""Day 14: how often does the overcharge checker accuse a supplier wrongly?

Part 1 (no API key):
  naive vs rules on 158 labelled bill lines: precision, recall, false alarms, $ caught
  why the naive checker raises false alarms
  rules with different tolerances: what a "don't bother me under $X" setting costs
Part 2 (needs an API key): Claude reads the contract and reviews lines
  naive + Claude: Claude reviews only the lines the naive checker flagged
  Claude on every line

Run: python evaluate.py            (both parts if a key is found)
     python evaluate.py --no-llm
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from detect import all_lines, naive, rules
from key import get_key

RESULTS = Path(__file__).resolve().parent / "results"
LINES = list(all_lines())
TOTAL_OVER = sum(l["overcharge"] for _, l in LINES if l["truth"] == "over")
N_OVER = sum(l["truth"] == "over" for _, l in LINES)


def score(flags: list[bool]) -> dict:
    tp = sum(f and l["truth"] == "over" for f, (_, l) in zip(flags, LINES))
    fp = sum(f and l["truth"] == "ok" for f, (_, l) in zip(flags, LINES))
    fn = sum((not f) and l["truth"] == "over" for f, (_, l) in zip(flags, LINES))
    caught = sum(l["overcharge"] for f, (_, l) in zip(flags, LINES) if f and l["truth"] == "over")
    return {"flags": tp + fp, "caught": tp, "false_alarms": fp, "missed": fn,
            "precision": tp / (tp + fp) if tp + fp else 0.0, "recall": tp / (tp + fn),
            "dollars_caught": caught}


def row(name: str, s: dict, extra: str = "") -> str:
    return (f"{name:<22}{s['flags']:>6}{s['caught']:>8}{s['false_alarms']:>8}{s['missed']:>8}"
            f"{s['precision']:>11.0%}{s['recall']:>8.0%}{f'${s['dollars_caught']:,.2f}':>12}{extra}")


HEADER = f"{'checker':<22}{'flags':>6}{'caught':>8}{'false':>8}{'missed':>8}{'precision':>11}{'recall':>8}{'$ caught':>12}"


def part1() -> dict:
    print(f"\nPART 1: {len(LINES)} bill lines, {N_OVER} real overcharges worth ${TOTAL_OVER:,.2f}\n")
    print(HEADER)
    naive_flags = [naive(l, b)["flag"] for b, l in LINES]
    rules_flags = [rules(l, b)["flag"] for b, l in LINES]
    out = {"naive": score(naive_flags), "rules": score(rules_flags)}
    print(row("naive (price on file)", out["naive"]))
    print(row("rules (full contract)", out["rules"]))

    print("\nWhy the naive checker raised false alarms:")
    fa = Counter(l["kind"] for f, (b, l) in zip(naive_flags, LINES) if f and l["truth"] == "ok")
    for kind, n in fa.most_common():
        print(f"  {n:>3}  {kind}")
    missed = Counter(l["kind"] for f, (b, l) in zip(naive_flags, LINES) if not f and l["truth"] == "over")
    print("Real overcharges the naive checker missed:")
    for kind, n in missed.most_common():
        print(f"  {n:>3}  {kind}")

    print("\nRules checker with a tolerance (ignore lines overcharged by less than $X):\n")
    print(HEADER)
    out["tolerance"] = {}
    for tol in [0.0, 0.25, 1.00, 2.00, 5.00]:
        s = score([rules(l, b, tol)["flag"] for b, l in LINES])
        out["tolerance"][tol] = s
        print(row(f"rules, tolerance ${tol:.2f}", s))
    return out


def part2() -> dict:
    from llm_review import review

    print("\nPART 2: Claude reads the contract and reviews lines\n")
    naive_flags = [naive(l, b)["flag"] for b, l in LINES]
    verdicts = {}
    for (b, l) in LINES:
        verdicts[l["line_id"]] = review(l, b)
        v = verdicts[l["line_id"]]
        mark = "ok " if (v["verdict"] == "overcharge") == (l["truth"] == "over") else "BAD"
        print(f"  {l['line_id']:<8} {l['kind']:<24} truth={l['truth']:<5} claude={v['verdict']:<10} {mark}")

    def mode(review_mask):
        flags, human, cost = [], 0, 0.0
        human_real = 0
        for reviewed, (b, l) in zip(review_mask, LINES):
            if not reviewed:
                flags.append(False)
                continue
            v = verdicts[l["line_id"]]
            cost += v["cost"]
            flags.append(v["verdict"] == "overcharge")
            if v["verdict"] == "unsure":
                human += 1
                human_real += l["truth"] == "over"
        return score(flags), human, human_real, cost

    out = {}
    print(f"\n{HEADER}{'to human':>10}{'$ per 1k lines':>16}")
    for name, mask in [("naive + Claude review", naive_flags), ("Claude on every line", [True] * len(LINES))]:
        s, human, human_real, cost = mode(mask)
        out[name] = {**s, "to_human": human, "real_in_human_queue": human_real, "cost": cost}
        print(row(name, s, f"{human:>10}{1000 * cost / len(LINES):>16.2f}"))
    wrong = [l["line_id"] + ":" + l["kind"] for b, l in LINES
             if (verdicts[l["line_id"]]["verdict"] == "overcharge") != (l["truth"] == "over")
             and verdicts[l["line_id"]]["verdict"] != "unsure"]
    print("\nClaude got wrong (not counting 'unsure'):", ", ".join(wrong) or "none")
    out["verdicts"] = verdicts
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-llm", action="store_true")
    args = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    out = {"part1": part1()}
    if not args.no_llm:
        print()
        if get_key():
            out["part2"] = part2()
        else:
            print("Part 2 skipped.")
    (RESULTS / "evaluate.json").write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved {RESULTS / 'evaluate.json'}")


if __name__ == "__main__":
    main()
