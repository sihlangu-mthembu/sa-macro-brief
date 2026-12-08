"""Release gates added after an audit on 8 December 2026 found ways a wrong report could still go out.

Each finding was reproduced by planting the error in synthetic data before the gate was written:

* A price 100x too small on the valuation date only raised a WARN, because the bad-tick rule needs a later
  price to see the reversal. YTD fund return went from +9.7% to -19.5% and the report would have been released.
  -> Large moves must be confirmed: a holding moving more than 15% in the first or last 3 trading days (where the
     bad-tick rule can't see both sides), or more than 40% on any day, blocks release until it is listed in
     analytics/approved_moves.csv with a reason and who approved it.
* If the price feed stops early for every instrument, the valuation date silently went back a week.
  -> Data freshness: the valuation date must be within 2 business days of the run date.
* The trading calendar comes from the Satrix 40 alone, so a day missing for it vanished for every instrument.
  -> Calendar gaps: days where most instruments traded but the calendar has no entry are reported.
* Duplicate rows for one instrument and day were resolved silently (the higher price won).
  -> Duplicate prices are reported, with the spread between the copies.
* A typo in the target weights was only caught indirectly (two other controls failed).
  -> Reference data is checked directly: weights sum to 100% per side, none negative, every holding classified,
     percentage limits between 0% and 100%.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

APPROVED = Path(__file__).with_name("approved_moves.csv")
CONFIRM_MOVE = 0.15        # a move this large in the last few days needs a person to confirm it
CONFIRM_DAYS = 3           # the bad-tick rule needs up to 3 later prices, so the last 3 days can't be cleared by it
CONFIRM_ANY = 0.40         # a move this large needs confirming whenever it happened
MAX_STALENESS = 2          # business days allowed between the valuation date and the run date


def approved_moves() -> pd.DataFrame:
    if not APPROVED.exists():
        return pd.DataFrame(columns=["instrument_id", "price_date", "reason", "approved_by"])
    a = pd.read_csv(APPROVED, dtype=str).fillna("")
    a = a[(a.reason.str.strip() != "") & (a.approved_by.str.strip() != "")]   # an approval needs both
    return a


def run(engine, as_of: dt.date | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (control rows for dq_results, unconfirmed recent moves)."""
    as_of = as_of or dt.date.today()
    rows = []

    # 1. large moves the bad-tick rule can't clear need a person to confirm them before release:
    #    over 15% in the last 3 days (no later prices yet) or the first 3 days (no earlier prices), and over 40%
    #    on any day (more likely a units error or an unadjusted split than a real move for a listed fund)
    days = engine.df("SELECT DISTINCT price_date FROM silver_prices ORDER BY price_date")
    ds = [pd.Timestamp(d).date() for d in days.price_date]
    edge = ds[:CONFIRM_DAYS + 1] + ds[-CONFIRM_DAYS:]
    in_edge = ", ".join(f"DATE '{d}'" for d in edge)
    moves = engine.df(f"""SELECT price_date, instrument_id, ret FROM silver_returns
                          WHERE instrument_id <> 'CASH' AND ((price_date IN ({in_edge}) AND ABS(ret) > {CONFIRM_MOVE})
                                                              OR ABS(ret) > {CONFIRM_ANY})""")
    moves["price_date"] = pd.to_datetime(moves.price_date).dt.date
    ok = approved_moves()
    ok_keys = {(r.instrument_id, str(r.price_date)[:10]) for r in ok.itertuples()}
    moves["approved"] = pd.Series([(i, str(d)) in ok_keys for i, d in zip(moves.instrument_id, moves.price_date)],
                                  index=moves.index, dtype=bool)
    open_moves = moves[~moves.approved]
    rows.append(("Large moves confirmed before release", "PASS" if open_moves.empty else "FAIL",
                 float(len(open_moves)), f"moves over {CONFIRM_MOVE:.0%} in the first or last {CONFIRM_DAYS} trading days, "
                 f"or over {CONFIRM_ANY:.0%} on any day, not yet approved in analytics/approved_moves.csv"))

    # 2. data freshness
    last = pd.Timestamp(engine.df("SELECT MAX(price_date) AS d FROM silver_prices").d[0]).date()
    gap = int(np.busday_count(last + dt.timedelta(days=1), as_of)) if as_of > last else 0
    rows.append(("Prices are fresh (valuation date close to the run date)", "PASS" if gap <= MAX_STALENESS else "FAIL",
                 float(gap), f"business days between the valuation date ({last}) and the run date ({as_of}); "
                 f"more than {MAX_STALENESS} means the feed stopped"))

    # 3. calendar gaps: most instruments traded but the calendar (Satrix 40) has no row
    n_inst = int(engine.df("SELECT COUNT(*) AS n FROM ref_instruments WHERE instrument_id <> 'CASH'").n[0])
    gaps = engine.df(f"""SELECT b.price_date FROM bronze_prices b
                         WHERE b.instrument_id <> 'CASH' AND b.price_date >= (SELECT MIN(price_date) FROM silver_calendar)
                           AND b.price_date <= (SELECT MAX(price_date) FROM silver_calendar)
                         GROUP BY b.price_date HAVING COUNT(DISTINCT b.instrument_id) >= {max(2, n_inst // 2)}
                         EXCEPT SELECT price_date FROM silver_calendar""")
    rows.append(("Trading calendar complete", "PASS" if gaps.empty else "WARN", float(len(gaps)),
                 "days most instruments traded but missing from the calendar (the Satrix 40 had no price), so they "
                 "were skipped for every holding"))

    # 4. duplicate prices for one instrument and day
    dup = engine.df("""SELECT instrument_id, price_date, COUNT(*) AS n, MAX(close) / NULLIF(MIN(close), 0) - 1 AS spread
                       FROM bronze_prices GROUP BY instrument_id, price_date HAVING COUNT(*) > 1""")
    rows.append(("No duplicate prices", "PASS" if dup.empty else "WARN", float(len(dup)),
                 "instrument-days with more than one price in the feed (the higher one is used)"))

    # 5. reference data checked directly
    w = engine.df("SELECT side, instrument_id, target_weight FROM ref_weights")
    inst = engine.df("SELECT instrument_id, asset_class FROM ref_instruments")
    lim = engine.df("SELECT rule_name, limit_value, unit FROM ref_limits")
    problems = []
    for side, g in w.groupby("side"):
        if abs(g.target_weight.sum() - 1) > 1e-9:
            problems.append(f"{side} target weights sum to {g.target_weight.sum():.2%}")
    if (w.target_weight < 0).any():
        problems.append("negative target weight")
    unclassified = set(w.instrument_id) - set(inst.dropna(subset=["asset_class"]).instrument_id)
    if unclassified:
        problems.append(f"no asset class for {sorted(unclassified)}")
    bad_lim = lim[(lim.unit == "pct") & ((lim.limit_value <= 0) | (lim.limit_value > 1))]
    if len(bad_lim):
        problems.append(f"percentage limits outside 0-100%: {list(bad_lim.rule_name)}")
    rows.append(("Reference data valid (weights, classes, limits)", "PASS" if not problems else "FAIL",
                 float(len(problems)), "; ".join(problems) or "target weights sum to 100% per side, all holdings "
                 "classified, limits in range"))

    out = pd.DataFrame(rows, columns=["check_name", "status", "measured", "detail"])
    return out, open_moves.drop(columns="approved")


def restatements(engine, prior_csv: Path, tol: float = 1e-6) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare closed months with the last published report. A vendor revising history (a corrected price, a
    re-adjusted dividend) silently changes numbers a client has already seen; that must be explained, not hidden."""
    cols = ["month_start", "published_fund", "now_fund", "published_bench", "now_bench", "change"]
    if not prior_csv.exists():
        return (pd.DataFrame([("Published months unchanged (no restatement)", "PASS", 0.0,
                               "no earlier report to compare with")], columns=["check_name", "status", "measured", "detail"]),
                pd.DataFrame(columns=cols))
    old = pd.read_csv(prior_csv)
    new = engine.df("SELECT month_start, port_ret, bench_ret FROM gold_returns_monthly")
    old["month_start"] = old.month_start.astype(str).str[:10]
    new["month_start"] = new.month_start.astype(str).str[:10]
    current = max(new.month_start)
    j = old.merge(new, on="month_start", suffixes=("_old", "_new"))
    j = j[j.month_start < current]                                    # only months that were already closed
    j["change"] = (j.port_ret_new - j.port_ret_old).abs().combine((j.bench_ret_new - j.bench_ret_old).abs(), max)
    moved = j[j.change > tol]
    out = moved.rename(columns={"port_ret_old": "published_fund", "port_ret_new": "now_fund",
                                "bench_ret_old": "published_bench", "bench_ret_new": "now_bench"})[cols]
    row = pd.DataFrame([("Published months unchanged (no restatement)", "PASS" if moved.empty else "WARN",
                         float(len(moved)), f"closed months whose fund or benchmark return changed by more than "
                         f"{tol:g} since the last published report")], columns=["check_name", "status", "measured", "detail"])
    return row, out
