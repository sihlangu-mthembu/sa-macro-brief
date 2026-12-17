"""Tests for the tagged brief, on the real 3 Dec 2026 market data.
Run: python -m pytest tests -q   (or: python tests/test_tags.py)"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from brief import ai, tags
from brief.factcheck import Checker

FX = json.load(open(os.path.join(os.path.dirname(__file__), "fixture_2026-12-03.json")))
FACTS = tags.build_facts(FX["markets"], FX["sarb"])
WORD = {1: "rose", -1: "fell"}
RAND_WORD = {1: "strengthened", -1: "weakened"}


def moved(key, p):
    return [k for k in FACTS if k == f"{key}.{p}"] and FACTS[f"{key}.{p}"].direction


def test_facts_mirror_the_rand():
    for p in ("1d", "1m"):
        u, r = FACTS[f"usdzar.{p}"], FACTS[f"rand.{p}"]
        assert r.text == u.text and r.direction == -u.direction
    assert FACTS["sarb.policy"].text.endswith("%")


def test_correct_line_passes_and_fills():
    d = FACTS["brent.1d"].direction
    line = f"Brent crude {WORD[d]} {{{{brent.1d}}}} on the day."
    assert tags.check_line(line, FACTS) == []
    assert "{{" not in tags.fill(line, FACTS)


def test_each_failure_kind_is_caught():
    d = FACTS["gold.1d"].direction
    good = f"Gold {WORD[d]} {{{{gold.1d}}}} on the day"
    assert tags.check_line(good, FACTS) == []
    assert tags.check_line(f"Gold {WORD[d]} 1.9% on the day", FACTS)                       # typed number
    assert tags.check_line(f"Gold {WORD[d]} {{{{gold.2d}}}} on the day", FACTS)            # unknown tag
    assert tags.check_line(f"Gold {WORD[-d]} {{{{gold.1d}}}} on the day", FACTS)           # wrong direction
    assert tags.check_line(f"Gold {WORD[d]} {{{{gold.1d}}}} this month", FACTS)            # wrong period
    assert tags.check_line(f"Gold {WORD[d]} {{{{gold.1d}}}}", FACTS)                       # no period
    assert tags.check_line(f"Oil {WORD[d]} {{{{gold.1d}}}} on the day", FACTS)             # wrong indicator


def test_every_change_needs_its_own_direction_word():
    # the first live run (17 Dec 2026) wrote "Rand 0.7% on the day, 2.4% this week": no directions at all
    assert tags.check_line("The rand {{rand.1d}} on the day", FACTS)
    d1, dm = FACTS["gold.1d"].direction, FACTS["gold.1m"].direction
    assert tags.check_line(f"Gold {WORD[d1]} {{{{gold.1d}}}} on the day and {{{{gold.1m}}}} this month", FACTS)
    assert tags.check_line(f"Gold {WORD[d1]} {{{{gold.1d}}}} on the day and {WORD[dm]} {{{{gold.1m}}}} this month",
                           FACTS) == []


def test_a_tag_alone_does_not_name_its_indicator():
    d = FACTS["brent.1d"].direction
    assert tags.check_line(f"Prices {WORD[d]} {{{{brent.1d}}}} on the day", FACTS)   # which prices? say Brent


def test_rand_must_use_rand_tags():
    d = FACTS["rand.1d"].direction
    assert tags.check_line(f"The rand {RAND_WORD[d]} {{{{rand.1d}}}} on the day", FACTS) == []
    assert tags.check_line(f"The rand {RAND_WORD[-d]} {{{{rand.1d}}}} on the day", FACTS)
    assert tags.check_line(f"The rand {RAND_WORD[d]} {{{{usdzar.1d}}}} on the day", FACTS)


def test_names_and_years_are_not_typed_numbers():
    d = FACTS["top40.ytd"].direction
    assert tags.check_line(f"The JSE Top 40 {WORD[d]} {{{{top40.ytd}}}} year to date in 2026", FACTS) == []


def test_filled_lines_pass_the_old_fact_check():
    """The two layers must agree: every correctly tagged move, once filled, passes the original checker."""
    checker = Checker(FX["markets"], FX["sarb"], [h for h, _ in FX["headlines"]])
    names = {"usdzar": "USD/ZAR", "top40": "The JSE Top 40", "sp500": "The S&P 500", "gold": "Gold",
             "platinum": "Platinum", "brent": "Brent crude", "copper": "Copper", "us10y": "US 10-year yields"}
    checked = 0
    for key, label in names.items():
        for p, words in (("1d", "on the day"), ("1m", "this month"), ("ytd", "year to date")):
            f = FACTS.get(f"{key}.{p}")
            if not f or not f.direction:
                continue
            line = f"{label} {WORD[f.direction]} {{{{{key}.{p}}}}} {words}."
            assert tags.check_line(line, FACTS) == [], line
            assert checker.check(tags.fill(line, FACTS)) is None, tags.fill(line, FACTS)
            checked += 1
    assert checked >= 12


def test_canaries_all_caught():
    d = FACTS["brent.1d"].direction
    lines = [f"Brent crude {WORD[d]} {{{{brent.1d}}}} on the day."]
    results = tags.run_canaries(lines, FACTS)
    assert {r["kind"] for r in results} >= {"typed number", "unknown tag", "direction swapped", "period swapped"}
    assert all(r["caught"] for r in results)


def test_tagged_brief_retries_then_fills(monkeypatch):
    d = FACTS["brent.1d"].direction
    good = f"Brent crude {WORD[d]} {{{{brent.1d}}}} on the day."
    bad = f"Brent crude {WORD[-d]} {{{{brent.1d}}}} on the day."
    replies = [
        {"headline": good, "what_moved": [good, bad], "so_what": [], "watch": [], "headline_refs": []},
        {"headline": good, "what_moved": [good], "so_what": [], "watch": [], "headline_refs": []},
    ]
    monkeypatch.setenv("GROQ_API_KEY", "test-not-a-real-key")
    monkeypatch.setattr(ai, "_ask", lambda provider, messages: replies.pop(0))
    news = [{"title": h, "source": s} for h, s in FX["headlines"]]
    out = ai.write_brief_tagged(FX["markets"], FX["sarb"], news, [])
    assert out["tags"]["retried"] and out["tags"]["dropped"] == 0
    assert "{{" not in out["headline"] and "%" in out["what_moved"][0]
    assert all(c["caught"] for c in out["tags"]["canaries"])


def test_lines_still_failing_are_dropped(monkeypatch):
    d = FACTS["brent.1d"].direction
    good = f"Brent crude {WORD[d]} {{{{brent.1d}}}} on the day."
    bad = "Brent jumped 9.9% on the day."
    reply = {"headline": good, "what_moved": [good, bad], "so_what": [], "watch": [], "headline_refs": []}
    monkeypatch.setenv("GROQ_API_KEY", "test-not-a-real-key")
    monkeypatch.setattr(ai, "_ask", lambda provider, messages: dict(reply, what_moved=list(reply["what_moved"])))
    news = [{"title": h, "source": s} for h, s in FX["headlines"]]
    out = ai.write_brief_tagged(FX["markets"], FX["sarb"], news, [])
    assert out["tags"]["dropped"] == 1 and len(out["what_moved"]) == 1
    assert out["fact_check"][0]["text"] == bad


def test_no_key_falls_back(monkeypatch):
    for k in ("GROQ_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    errors = []
    out = ai.write_brief(FX["markets"], FX["sarb"], [], errors)
    assert out["engine"].startswith("Rule-based")


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))


# ---------- claims written without a tag (step 2) ----------
def test_untagged_claim_against_the_period_said():
    dm = FACTS["gold.1m"].direction
    assert tags.check_claims(f"Gold {WORD[dm]} this month.", FACTS) == []
    assert tags.check_claims(f"Gold {WORD[-dm]} this month.", FACTS)
    assert tags.check_line(f"Gold {WORD[-dm]} this month.", FACTS)            # part of the line check


def test_group_word_needs_every_metal_to_agree():
    ds = {FACTS[f"{k}.1m"].direction for k in ("gold", "platinum", "copper")}
    if len(ds) == 1:
        d = ds.pop()
        bad = f"Miners benefit from {'lower' if d > 0 else 'higher'} metal prices this month."
        got = tags.check_claims(bad, FACTS)
        assert got and all(k in got[0] for k in ("gold", "platinum", "copper"))


def test_rand_claims_are_read_the_rand_way():
    d = FACTS["rand.1m"].direction
    assert tags.check_claims(f"The rand {RAND_WORD[d]} this month.", FACTS) == []
    got = tags.check_claims(f"The rand {RAND_WORD[-d]} this month.", FACTS)
    assert got and "the rand" in got[0]


def test_no_period_checked_against_day_and_month():
    d1, dm = FACTS["gold.1d"].direction, FACTS["gold.1m"].direction
    assert tags.check_claims(f"Gold {WORD[d1]}.", FACTS) == []                 # true on the day: fine
    if d1 == dm:
        assert tags.check_claims(f"Gold {WORD[-d1]}.", FACTS)                  # wrong on both readings


def test_phrasings_that_are_not_claims_about_the_indicator():
    # real lines from published briefs: whatever the day's data, these must never be read as claims about
    # the dollar, a unit (R/$), mining companies or reported news
    for line in ["Importers face higher costs as the rand weakens against the dollar",
                 "Rand weaker as USD/ZAR rises",
                 "USD/ZAR up 0.1% on the day, making the rand weaker (17.3897 R/$)",
                 "Importers face higher costs as a weaker rand raises dollar-priced inputs",
                 "Platinum producers gained ground",
                 "According to reports, oil rose sharply"]:
        said = [p.split("' says ", 1)[1].split(" ")[0] for p in tags.check_claims(line, FACTS)]
        assert not {"dollar", "r/$", "platinum", "oil"} & set(said), line
