# False Alarm (Day 14)

How often does an overcharge checker accuse a supplier wrongly?

Catching overcharges is only useful if the owner trusts the flags. One wrong
accusation costs more goodwill than the catch is worth, so this build measures
**precision** (how many flags are real) next to **recall** (how many overcharges get caught).

## The data
30 bills, 158 lines from 3 suppliers, every line labelled. 35 real overcharges
($439.84) and 123 legitimate lines, including the tricky ones: announced price
increases, volume prices, case vs unit pricing, prices shown rounded, allowed
fuel surcharges, and a price lock that beats the list price.

## The checkers
- **naive:** billed unit price vs the price on file.
- **rules:** what the contract says the line should cost (dates, locks, volume
  prices, cases, rounding, surcharges), with an optional dollar tolerance.
- **Claude review:** Claude Haiku reads the contract text and returns a forced,
  structured verdict: overcharge, ok, or unsure (sent to a person). Tested on the
  naive checker's flags and on every line.

## Run
```
pip install -r requirements.txt
python scripts/make_data.py   # optional: data is already generated
python evaluate.py --no-llm   # part 1, no API key
python evaluate.py            # + Claude review (key from env, .env or clipboard)
streamlit run app.py
```
Idea from Firas Jamli's comment on my StoreIO post: "track how often it flags an overcharge that is not one."
