"""Regression tests for the fact-check and headline filter, using the real 3 Dec 2026 brief.
Run: python -m pytest tests -q   (or: python tests/test_factcheck.py)"""
import copy, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from brief.factcheck import Checker, fact_check
from brief.fetch import excluded, is_duplicate, _words
from brief.analyse import fmt_value

FX = json.load(open(os.path.join(os.path.dirname(__file__), "fixture_2026-12-03.json")))
HEADS = [h for h, _ in FX["headlines"]]
C = Checker(FX["markets"], FX["sarb"], HEADS)


def ok(s): return C.check(s) is None


def test_direction_against_data():
    assert not ok("Rand slips as oil rebounds and gold softens")              # all three wrong on the day
    assert not ok("USD/ZAR at 17.36 R/$, up 0.3% on the day")                  # USD/ZAR was down 0.28%
    assert not ok("Higher metal prices this month help miners")                # gold, platinum, copper down 1M
    assert ok("Brent crude at $92.59/bbl, down 2.3% on the day but up 52.2% YTD")
    assert ok("Rand firms 0.3% against the dollar today")
    assert ok("Rand weakens this month, with USD/ZAR up 4.6%")
    assert ok("Copper up 3.5% today")


def test_numbers_tied_to_their_indicator():
    assert not ok("Gold up 2.3% on the day")                                   # 2.3% was Brent's move
    assert not ok("Petrol price cut of R3.52 per litre expected")              # in no data and no headline
    assert ok("Gold at $3,696/oz, up 1.9% on the day but down 14.9% YTD")
    assert ok("JSE Top 40 at R102.16, up 0.5% on the day")
    assert ok("Prime at 10.75% and repo at 7.25%")
    assert ok("South African mining giant ups bid to R486 billion")            # figure from a headline


def test_period_and_subject_from_live_run():
    # 3 Dec 13:18 run: USD/ZAR -0.6% on the day, +4.2% on the month
    c = Checker([{**m, "value": 17.3057, "chg": {**m["chg"], "1D": -0.0062, "1M": 0.042}} if m["key"] == "usdzar" else m for m in FX["markets"]], FX["sarb"], HEADS)
    assert c.check("USD/ZAR at 17.3057 R/$, down 0.6% on the day indicating a stronger rand but up 4.2% month\u2010to\u2010month") is None
    assert c.check("USD/ZAR down 0.6% on the day but down 4.2% month-to-month") is not None   # wrong for the month
    assert c.check("Exporters benefit from a stronger dollar") is not None                     # dollar weaker on the day
    assert c.check("Exporters benefit from a stronger dollar this month") is None
    assert c.check("The rand weakens against the dollar this month") is None
    assert "rand stronger" in c.check("The rand weakened on the day")
    assert c.check("Importers benefit from a stronger rand, lowering foreign-currency costs for fuel and inputs") is None


def test_attributed_headline_claims():
    assert ok("Reuters reports the rand slipped as oil rebounded")             # a headline says so
    assert not ok("Reuters reports platinum slumped")                          # no headline says so


def test_full_brief_from_3_december():
    b = copy.deepcopy(FX["brief"])
    report = fact_check(b, FX["markets"], FX["sarb"], HEADS)
    removed = {r["text"][:20] for r in report}
    assert "Rand slips as oil re" in removed and "USD/ZAR at 17.36 R/$" in removed
    assert any(x.startswith("Gold at $3,696/oz") for x in b["what_moved"])


def test_headline_filter():
    seen, kept = [], []
    for t, src in FX["headlines"]:
        if excluded(t, src) or is_duplicate(t, seen):
            continue
        seen.append(_words(t)); kept.append(t)
    text = " ".join(kept).lower()
    assert "lotto" not in text and "powerball" not in text and "should i" not in text and "fixtures" not in text
    assert sum("ntpc" in t.lower() for t in kept) == 1
    assert len(kept) == 17


def test_formatting():
    assert fmt_value(10216.0, "ZAc") == "R102.16 (10,216c)"
    assert fmt_value(7401.26, "points") == "7,401 points"
    assert fmt_value(17.36377, "R per $") == "17.3638 R per $"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("ok", name)
