"""Known-good tests for the fund analytics SQL. Run: python -m pytest tests/test_fund_analytics.py

The attribution test feeds the real SQL a two-asset-class fund whose answer was worked out by hand:

  Fund:      Equity A1 60%, Bonds B 40%      February returns: A1 +10%, A2 +5%, B +2%
  Benchmark: Equity A2 50%, Bonds B 50%
  Rp = .6*.10 + .4*.02 = 6.8%    Rb = .5*.05 + .5*.02 = 3.5%    active = 3.3%
  Equity:  allocation (.6-.5)*(.05-.035) = 0.15%   selection .5*(.10-.05) = 2.5%   interaction .1*.05 = 0.5%
  Bonds:   allocation (.4-.5)*(.02-.035) = 0.15%   selection 0                    interaction 0
  Effects sum: 0.15 + 2.5 + 0.5 + 0.15 = 3.3% = active return
"""
import math
from datetime import date

import pandas as pd
import pytest

from analytics import engine


def tiny_engine(limits=None):
    e = engine.DuckDB()
    prices = [(date(2025, 1, 31), "STX40", 100.0), (date(2025, 1, 31), "A1", 100.0), (date(2025, 1, 31), "B", 100.0),
              (date(2025, 2, 3), "STX40", 105.0), (date(2025, 2, 3), "A1", 110.0), (date(2025, 2, 3), "B", 102.0)]
    e.put("bronze_prices", pd.DataFrame(prices, columns=["price_date", "instrument_id", "close"]))
    e.put("ref_instruments", pd.DataFrame([
        {"instrument_id": "A1", "name": "A1", "ticker": None, "asset_class": "Equity", "reg28_category": "Equity", "is_offshore": False, "is_cis": True},
        {"instrument_id": "STX40", "name": "A2", "ticker": None, "asset_class": "Equity", "reg28_category": "Equity", "is_offshore": False, "is_cis": True},
        {"instrument_id": "B", "name": "B", "ticker": None, "asset_class": "Bonds", "reg28_category": "Debt", "is_offshore": False, "is_cis": True}]))
    e.put("ref_weights", pd.DataFrame([("portfolio", "A1", .6), ("portfolio", "B", .4), ("benchmark", "STX40", .5),
                                       ("benchmark", "B", .5)], columns=["side", "instrument_id", "target_weight"]))
    lim = [tuple(x) + ("pct",) if len(x) == 7 else tuple(x) for x in (limits or [(1, "REG28", "Equities", "Equity", "max", 0.75, 0.02)])]
    e.put("ref_limits", pd.DataFrame(lim, columns=["limit_id", "regime", "rule_name", "dimension", "kind", "limit_value",
                                                   "warn_buffer", "unit"]))
    engine.build(e, inception="2025-01-31")
    return e


def test_brinson_fachler_matches_hand_worked_example():
    a = tiny_engine().df("SELECT * FROM gold_attribution_monthly WHERE month_start = DATE '2025-02-01'").set_index("asset_class")
    assert a.rp_total.iloc[0] == pytest.approx(0.068) and a.rb_total.iloc[0] == pytest.approx(0.035)
    assert a.loc["Equity", "allocation"] == pytest.approx(0.0015)
    assert a.loc["Equity", "selection"] == pytest.approx(0.025)
    assert a.loc["Equity", "interaction"] == pytest.approx(0.005)
    assert a.loc["Bonds", "allocation"] == pytest.approx(0.0015)
    assert a.loc["Bonds", "selection"] == pytest.approx(0) and a.loc["Bonds", "interaction"] == pytest.approx(0)
    assert a.total_effect.sum() == pytest.approx(0.033)


def test_fund_return_from_daily_weights_matches_hand_calc():
    r = tiny_engine().df("SELECT * FROM gold_returns_daily WHERE price_date = DATE '2025-02-03'")
    assert r.port_ret[0] == pytest.approx(0.068) and r.bench_ret[0] == pytest.approx(0.035)


def test_compliance_flags_breach_and_warning_on_drifted_weights():
    # after Feb 3 the fund holds 0.6*1.10 / 1.068 = 61.8% equity
    lim = [(1, "MANDATE", "Equity max 60%", "Equity", "max", 0.60, 0.02),
           (2, "MANDATE", "Equity max 63%", "Equity", "max", 0.63, 0.02),
           (3, "MANDATE", "Equity max 70%", "Equity", "max", 0.70, 0.02)]
    c = tiny_engine(lim).df("SELECT rule_name, exposure, status FROM gold_compliance_daily WHERE price_date = DATE '2025-02-03'")
    c = c.set_index("rule_name")
    assert c.loc["Equity max 60%", "exposure"] == pytest.approx(0.66 / 1.068)
    assert c.status.to_dict() == {"Equity max 60%": "BREACH", "Equity max 63%": "WARN", "Equity max 70%": "PASS"}


def test_carino_linking_adds_up_to_compounded_active_return():
    m = pd.DataFrame([
        {"month_start": date(2025, 1, 1), "asset_class": "X", "rp_total": .05, "rb_total": .02, "allocation": .01, "selection": .015, "interaction": .005},
        {"month_start": date(2025, 2, 1), "asset_class": "X", "rp_total": -.03, "rb_total": .01, "allocation": -.02, "selection": -.01, "interaction": -.01},
    ])
    out = engine.carino(m, "2025-01-01")
    rp, rb = 1.05 * .97 - 1, 1.02 * 1.01 - 1
    assert out.total_effect.sum() == pytest.approx(rp - rb, abs=1e-14)
    assert out.active_ret[0] == pytest.approx(rp - rb)


def test_bad_tick_removed_and_gap_filled():
    e = tiny_engine()
    e.put("bronze_prices", pd.DataFrame(
        [(date(2025, 1, d), "STX40", 100.0) for d in (27, 28, 29, 30, 31)] +
        [(date(2025, 1, 27), "A1", 100.0), (date(2025, 1, 28), "A1", 1000.0), (date(2025, 1, 29), "A1", 101.0),
         (date(2025, 1, 31), "A1", 102.0)] + [(date(2025, 1, d), "B", 100.0) for d in (27, 28, 29, 30, 31)],
        columns=["price_date", "instrument_id", "close"]))
    engine.build(e, inception="2025-01-27")
    p = e.df("SELECT * FROM silver_prices WHERE instrument_id = 'A1' ORDER BY price_date")
    assert p.is_bad_tick.tolist() == [False, True, False, False, False]
    assert p.close.tolist() == [100.0, 100.0, 101.0, 101.0, 102.0]       # tick replaced, Jan 30 gap filled
    assert p.is_filled.tolist() == [False, True, False, True, False]


# ------------------------------------------------------------------ commentary fact-check
from analytics.commentary import check_sentence  # noqa: E402

FACTS = [
    {"id": "fund_month", "value": 0.0164, "keys": ["fund", "portfolio"], "unit": "%"},
    {"id": "bench_month", "value": -0.0022, "keys": ["benchmark"], "unit": "%"},
    {"id": "active_month", "value": 0.0186, "keys": ["active", "fund", "benchmark", "outperform", "lag"], "unit": "pp"},
    {"id": "active_ytd", "value": -0.1182, "keys": ["active", "fund", "benchmark"], "unit": "pp"},
    {"id": "total_effect_month_SA equity", "value": -0.0071, "keys": ["sa equity", "equity"], "unit": "pp"},
    {"id": "te_1y", "value": 0.0312, "keys": ["tracking error"], "unit": "%"},
]


def test_true_sentences_pass():
    assert check_sentence("In November 2026 the fund returned 1.64% against the benchmark's -0.22%.", FACTS) is None
    assert check_sentence("Over one year the tracking error was 3.12%.", FACTS) is None
    assert check_sentence("In November 2026 SA equity detracted 0.71 percentage points.", FACTS) is None


def test_invented_number_fails():
    assert "not in the data" in check_sentence("In November 2026 the fund returned 2.10%.", FACTS)


def test_right_number_wrong_label_fails():
    assert "not for what" in check_sentence("Over one year the tracking error was 1.64%.", FACTS)


def test_wrong_direction_fails():
    assert "lagged" in check_sentence("Year to date the fund outperformed its benchmark.", FACTS)
    assert "detracted" in check_sentence("In November 2026 SA equity added to returns.", FACTS)


def test_wrong_sign_fails():
    assert "sign" in check_sentence("In November 2026 the fund returned -1.64%.", FACTS)


def test_mixed_sentence_judges_each_asset_class_separately():
    facts = FACTS + [{"id": "total_effect_month_Commodities", "value": -0.0012, "keys": ["commodities"], "unit": "pp"}]
    facts[4] = {**facts[4], "value": 0.0008}
    assert check_sentence("In November 2026 SA equity added 0.08 percentage points, while commodities detracted "
                          "0.12 percentage points.", facts) is None


def test_limit_wording_must_match_status():
    facts = FACTS + [{"id": "limit_SA equity (fund mandate)", "value": 0.4033, "unit": "%", "keys": ["sa", "equity"],
                      "label": "SA equity (fund mandate): exposure 40.3% vs minimum 35% (PASS)"}]
    assert "breach" in check_sentence("In November 2026 SA equity of 40.33% exceeds its limit.", facts)
    assert check_sentence("In November 2026 SA equity was 40.33%, above its 35% minimum.".replace("35% ", ""), facts) is None


def test_bare_numbers_are_checked_too():
    assert check_sentence("In November 2026 SA equity detracted (total -0.71).", FACTS) is None
    assert "not in the data" in check_sentence("In November 2026 SA equity detracted (total -0.93).", FACTS)


# ------------------------------------------------------------------ linking methods
from analytics import flows, linking  # noqa: E402

THREE_MONTHS = pd.DataFrame([
    {"month_start": date(2025, 1, 1), "asset_class": "X", "rp_total": .05, "rb_total": .02, "allocation": .01, "selection": .015, "interaction": .005},
    {"month_start": date(2025, 1, 1), "asset_class": "Y", "rp_total": .05, "rb_total": .02, "allocation": .0, "selection": .0, "interaction": .0},
    {"month_start": date(2025, 2, 1), "asset_class": "X", "rp_total": -.03, "rb_total": .01, "allocation": -.02, "selection": -.01, "interaction": -.005},
    {"month_start": date(2025, 2, 1), "asset_class": "Y", "rp_total": -.03, "rb_total": .01, "allocation": -.005, "selection": .0, "interaction": .0},
    {"month_start": date(2025, 3, 1), "asset_class": "X", "rp_total": .04, "rb_total": .03, "allocation": .004, "selection": .003, "interaction": .001},
    {"month_start": date(2025, 3, 1), "asset_class": "Y", "rp_total": .04, "rb_total": .03, "allocation": .002, "selection": .0, "interaction": .0},
])


@pytest.mark.parametrize("method", linking.METHODS)
def test_every_linking_method_adds_up_exactly(method):
    out = linking.link(THREE_MONTHS, "2025-01-01", method)
    rp, rb = 1.05 * .97 * 1.04 - 1, 1.02 * 1.01 * 1.03 - 1
    assert out.total_effect.sum() == pytest.approx(rp - rb, abs=1e-14)


def test_grap_matches_hand_worked_two_month_example():
    # GRAP: month 1 effects grown by the benchmark's month 2 (1.01); month 2 effects by the fund's month 1 (1.05)
    m = THREE_MONTHS[THREE_MONTHS.month_start < date(2025, 3, 1)]
    out = linking.link(m, "2025-01-01", "grap").set_index("asset_class")
    assert out.loc["X", "allocation"] == pytest.approx(.01 * 1.01 + -.02 * 1.05)
    assert out.loc["Y", "allocation"] == pytest.approx(-.005 * 1.05)


def test_linking_methods_agree_for_a_single_month():
    m = THREE_MONTHS[THREE_MONTHS.month_start == date(2025, 1, 1)]
    vals = [linking.link(m, "2025-01-01", x).total_effect.sum() for x in linking.METHODS]
    assert max(vals) - min(vals) < 1e-14 and vals[0] == pytest.approx(.03)


# ------------------------------------------------------------------ cash flows: TWR vs MWR
def _value(rets, flows_by_day):
    days = pd.bdate_range("2025-01-02", periods=len(rets)).date
    r = pd.DataFrame({"price_date": days, "port_ret": rets})
    fl = pd.DataFrame([{"flow_date": days[i], "amount": a, "label": "t"} for i, a in flows_by_day.items()],
                      columns=["flow_date", "amount", "label"])
    return flows.value_daily(r, fl), days


def test_flows_do_not_change_the_time_weighted_return():
    v0, _ = _value([.01, -.02, .03], {})
    v1, _ = _value([.01, -.02, .03], {0: 50e6, 1: -20e6})
    twr = lambda v: float((1 + v.port_ret).prod() - 1)  # noqa: E731
    assert twr(v0) == pytest.approx(twr(v1))
    assert v1.close_value.iloc[-1] != pytest.approx(v0.close_value.iloc[-1])
    assert (v1.units * v1.unit_price - v1.close_value).abs().max() < 1e-6


def test_money_in_before_a_fall_lowers_the_money_weighted_return():
    # R100m, +10% day 1, then R100m arrives, then -10%: TWR = 1.1*0.9-1 = -1%; MWR is worse (more money lost)
    v, days = _value([.10, -.10], {0: 100e6})
    md = flows.monthly_dietz(v)
    out = flows.period_returns(v, md, {"All": days[0]}).iloc[0]
    assert out.twr_daily == pytest.approx(-0.01)
    assert out.mwr_period < out.twr_daily
    assert out.close_value == pytest.approx((100e6 * 1.1 + 100e6) * 0.9)


def test_irr_known_answer():
    # pay 100 now, get 110 in one year: 10%
    assert flows.irr([(0, -100), (1, 110)]) == pytest.approx(0.10, abs=1e-9)


def test_modified_dietz_hand_worked():
    # one month: open 100m, +R50m at end of day 1 of a 3-day month; values from the daily path
    v, _ = _value([.0, .02, .01], {0: 50e6})
    md, begin, net, weighted = flows.modified_dietz(v, v.price_date.iloc[0], v.price_date.iloc[-1])
    end_v = 150e6 * 1.02 * 1.01
    span = (pd.Timestamp(v.price_date.iloc[-1]) - (pd.Timestamp(v.price_date.iloc[0]) - pd.Timedelta(days=1))).days
    w = (pd.Timestamp(v.price_date.iloc[-1]) - pd.Timestamp(v.price_date.iloc[0])).days / span
    assert md == pytest.approx((end_v - 100e6 - 50e6) / (100e6 + w * 50e6))


# ------------------------------------------------------------------ checks for the checks
def test_every_canary_is_caught_and_review_queue_is_ranked():
    from analytics import ingest, review
    ingest.main(["--synthetic"])
    live = engine.run()["engine"]
    can = review.canaries(live)
    assert len(can) >= 12 and (can.result == "CAUGHT").all(), can[can.result != "CAUGHT"].to_string()
    q, funnel = review.queue(live, {"commentary": {}, "removed": [{"text": "x", "reason": "y"}]})
    order = {"High": 1, "Medium": 2, "Low": 3}
    assert list(q.priority.map(order)) == sorted(q.priority.map(order))
    assert funnel.checked.sum() > 50 * funnel.for_review.sum()      # the point: few items reach a person


def test_bn90_fund_of_funds_rules():
    # after Feb 3: A1 = .66/1.068 = 61.8% of the fund, B = .408/1.068 = 38.2%; both are CIS portfolios
    lim = [(1, "BN90", "Largest portfolio max 75%", "largest_cis", "max", 0.75, 0.05),
           (2, "BN90", "Largest portfolio max 60%", "largest_cis", "max", 0.60, 0.0),
           (3, "BN90", "At least two portfolios", "cis_count", "min", 2, 0, "count"),
           (4, "BN90", "At least three portfolios", "cis_count", "min", 3, 0, "count")]
    c = tiny_engine(lim).df("SELECT rule_name, exposure, status FROM gold_compliance_daily WHERE price_date = DATE '2025-02-03'")
    c = c.set_index("rule_name")
    assert c.loc["Largest portfolio max 75%", "exposure"] == pytest.approx(0.66 / 1.068)
    assert c.status.to_dict() == {"Largest portfolio max 75%": "PASS", "Largest portfolio max 60%": "BREACH",
                                  "At least two portfolios": "PASS", "At least three portfolios": "BREACH"}


# ------------------------------------------------------------------ audit 8 December 2026: release gates
from analytics import commentary, config, gates  # noqa: E402


def _synthetic_engine(mutate=None, refs=None, as_of=None):
    from analytics import ingest
    df = ingest.synthetic(config.INCEPTION, seed=21)
    days = sorted(df.price_date.unique())
    df = mutate(df, days) if mutate else df
    df["source"], df["loaded_at"] = "t", "t"
    e = engine.DuckDB()
    e.put("bronze_prices", engine.with_cash(df))
    for t, f in (refs or engine.ref_frames()).items():
        e.put(t, f)
    engine.build(e, as_of=as_of)
    return e, days


def _status(e, name):
    return e.df("SELECT check_name, status FROM dq_results").set_index("check_name").status[name]


def test_valuation_date_error_blocks_release_until_approved(tmp_path, monkeypatch):
    def tick(df, days):
        i = df[(df.instrument_id == "STX500") & (df.price_date == days[-1])].index[0]
        df.loc[i, "close"] /= 100
        return df
    e, days = _synthetic_engine(tick)
    assert _status(e, "Large moves confirmed before release") == "FAIL"
    # an approval without a name doesn't count; with a reason and a name, the gate opens
    f = tmp_path / "approved.csv"
    monkeypatch.setattr(gates, "APPROVED", f)
    f.write_text(f"instrument_id,price_date,reason,approved_by\nSTX500,{days[-1]},checked,\n")
    assert _synthetic_engine(tick)[0].df("SELECT status FROM dq_results WHERE check_name LIKE 'Large moves%'").status[0] == "FAIL"
    f.write_text(f"instrument_id,price_date,reason,approved_by\nSTX500,{days[-1]},confirmed with issuer,Analyst A\n")
    assert _synthetic_engine(tick)[0].df("SELECT status FROM dq_results WHERE check_name LIKE 'Large moves%'").status[0] == "PASS"


def test_two_day_error_is_removed():
    def two(df, days):
        m = (df.instrument_id == "STXIND") & df.price_date.isin(days[200:202])
        df.loc[m, "close"] /= 100
        return df
    e, days = _synthetic_engine(two)
    bad = e.df("SELECT price_date FROM silver_prices WHERE instrument_id = 'STXIND' AND is_bad_tick")
    assert {str(d)[:10] for d in bad.price_date} >= {str(days[200]), str(days[201])}


def test_stale_feed_and_reference_data_fail():
    import datetime as dt
    e, days = _synthetic_engine(as_of=dt.date(2030, 1, 7))
    assert _status(e, "Prices are fresh (valuation date close to the run date)") == "FAIL"
    refs = engine.ref_frames()
    w = refs["ref_weights"]
    w.loc[(w.side == "benchmark") & (w.instrument_id == "STX40"), "target_weight"] = 0.40
    e, _ = _synthetic_engine(refs=refs)
    assert _status(e, "Reference data valid (weights, classes, limits)") == "FAIL"


def test_restatement_of_a_closed_month_is_flagged(tmp_path):
    e, _ = _synthetic_engine()
    pub = e.df("SELECT * FROM gold_returns_monthly")
    path = tmp_path / "m.csv"
    pub.to_csv(path, index=False)
    row, moved = gates.restatements(e, path)
    assert row.status[0] == "PASS" and moved.empty
    pub.loc[0, "port_ret"] += 0.001                       # the published January figure differs from today's
    pub.to_csv(path, index=False)
    row, moved = gates.restatements(e, path)
    assert row.status[0] == "WARN" and len(moved) == 1


def test_commentary_period_and_words():
    facts = [{"id": "fund_ytd", "label": "", "value": 0.0939, "keys": ["fund"], "unit": "%", "period": "ytd"},
             {"id": "fund_month", "label": "", "value": 0.012, "keys": ["fund"], "unit": "%", "period": "month"}]
    assert commentary.check_sentence("The fund returned 9.39% year to date.", facts) is None
    assert "ytd figure" in commentary.check_sentence("The fund returned 9.39% this month.", facts)
    assert "words" in commentary.check_sentence("The fund returned about nine percent this year.", facts)


def test_claims_with_no_number():
    """Added 10 Dec: forecasts, unsupported explanations, markets not in the facts, and wrong superlatives."""
    facts = [{"id": "fund_ytd", "label": "", "value": 0.017, "keys": ["fund"], "unit": "%", "period": "ytd"},
             {"id": "total_effect_ytd_SA equity", "label": "", "value": 0.0103, "keys": ["sa equity", "equity"],
              "unit": "pp", "period": "ytd"},
             {"id": "total_effect_ytd_Commodities", "label": "", "value": -0.0035, "keys": ["commodities"],
              "unit": "pp", "period": "ytd"}]
    assert "forecast" in commentary.check_sentence("The fund should continue to outperform.", facts)
    assert "isn't in the facts" in commentary.check_sentence(
        "Year to date returns were driven by favourable market conditions.", facts)
    assert commentary.check_sentence("Year to date returns were driven by SA equity selection.", facts) is None
    assert "mining" in commentary.check_sentence("Year to date mining shares lifted the fund.", facts)
    assert commentary.check_sentence("Year to date SA equity was the biggest contributor.", facts) is None
    assert "biggest contributor" in commentary.check_sentence("Year to date commodities was the biggest contributor.", facts)
    assert commentary.check_sentence("Year to date SA equity was the biggest detractor.", facts) is not None
    # abstention: once commodities is gone from the facts, a sentence about it can't stand
    without = [x for x in facts if "commodities" not in x["keys"]]
    assert "isn't in the facts" in commentary.check_sentence("Year to date commodities detracted.", without)
    # gold is the fund's commodities holding, so it reads as commodities
    assert commentary.check_sentence("Year to date gold detracted.", facts) is None


def test_red_team_escapes_are_closed():
    """10 Dec red-team pass: sentences written to slip past the checker. Each one used to pass."""
    facts = [{"id": "fund_month", "label": "Fund return, November 2026", "value": 0.0071, "keys": ["fund", "portfolio"],
              "unit": "%", "period": "month"},
             {"id": "bench_month", "label": "Benchmark return, November 2026", "value": 0.0053, "keys": ["benchmark"],
              "unit": "%", "period": "month"},
             {"id": "active_month", "label": "Active return, November 2026", "value": 0.0018,
              "keys": ["active", "fund", "benchmark"], "unit": "pp", "period": "month"},
             {"id": "total_effect_month_SA equity", "label": "", "value": 0.0008, "keys": ["sa equity", "equity"],
              "unit": "pp", "period": "month"},
             {"id": "total_effect_month_Commodities", "label": "", "value": -0.0012, "keys": ["commodities"],
              "unit": "pp", "period": "month"}]
    bad = ["In November 2026 the fund returned 0.53%, ahead of the benchmark.",   # benchmark's number, both named
           "In October 2026 the fund returned 0.71%.",                            # wrong month
           "In November 2025 the fund returned 0.71%.",                           # wrong year
           "In November 2026 the fund returned 9 percent.",                       # integer with 'percent'
           "In November 2026 SA equity did not add value.",                       # negation
           "In November 2026 commodities were a tailwind.",                       # direction word
           "The fund may continue to outperform.",                                # hedged forecast
           "Investors should consider adding exposure.",                          # advice
           "Global markets rallied in November 2026.",                            # story not in the facts
           "In November 2026 the JSE rose, helping the fund.",                    # index not in the facts
           "SA equity rose in November 2026 on strong company earnings.",         # cause with no connector
           "In November 2026 commodities were the best-performing asset class.",  # superlative synonym
           "In November 2026 the fund did not outperform the benchmark."]         # negated fund claim
    for sentence in bad:
        assert commentary.check_sentence(sentence, facts) is not None, sentence
    good = ["In November 2026 the fund returned 0.71% against the benchmark's 0.53%.",
            "In November 2026 the fund returned 0.71%, against 0.53% for the benchmark.",
            "In November 2026 SA equity was the standout.",
            "In November 2026 SA equity added 0.08 percentage points and commodities detracted 0.12."]
    for sentence in good:
        assert commentary.check_sentence(sentence, facts) is None, sentence
