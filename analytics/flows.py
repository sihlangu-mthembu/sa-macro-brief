"""Fund value with external cash flows, and the two kinds of return.

* Time-weighted return (TWR) measures the manager: it chains each day's return, so money flowing in or out
  has no effect. Computed two ways:
    - daily valuation (exact): the fund is valued every day and each day's return is chained;
    - Modified Dietz (approximation used when only month-end values exist): each month's gain divided by
      the opening value plus each flow weighted by the share of the month it was invested; months chained.
* Money-weighted return (MWR) measures the client's experience: the internal rate of return (IRR) on the
  opening value, every flow and the closing value, so the timing of flows matters.

The fund is unitised like a real collective investment: flows buy or redeem units at that day's unit price.
Flows are applied at the end of the day they arrive (after that day's return). Illustrative flows from config.
"""
from __future__ import annotations

import pandas as pd

from . import config


def flows_table(days: pd.Series) -> pd.DataFrame:
    """Config flows moved to the next trading day on or after their date; flows after the last day dropped."""
    days = pd.Series(sorted(pd.to_datetime(days)))
    rows = []
    for d, amt, label in config.FLOWS:
        d = pd.Timestamp(d)
        later = days[days >= d]
        if later.empty or d < days.iloc[0]:
            continue
        rows.append({"flow_date": later.iloc[0].date(), "amount": float(amt), "label": label})
    return pd.DataFrame(rows, columns=["flow_date", "amount", "label"])


def value_daily(returns: pd.DataFrame, flows: pd.DataFrame) -> pd.DataFrame:
    """returns: price_date, port_ret. End-of-day fund value, unit price and units in issue."""
    r = returns.sort_values("price_date").reset_index(drop=True)
    cf = flows.groupby("flow_date").amount.sum() if len(flows) else pd.Series(dtype=float)
    value, price, units = config.INITIAL_VALUE, 100.0, config.INITIAL_VALUE / 100.0
    rows = []
    for d, ret in zip(r.price_date, r.port_ret):
        open_value = value
        price *= 1 + ret
        gain = open_value * ret
        flow = float(cf.get(d, 0.0))
        value = open_value + gain + flow
        units += flow / price
        rows.append({"price_date": d, "port_ret": float(ret), "open_value": open_value, "gain": gain, "flow": flow,
                     "close_value": value, "unit_price": price, "units": units})
    return pd.DataFrame(rows)


def irr(cash: list[tuple[float, float]]) -> float:
    """IRR for (time, amount) pairs, time in whatever unit the rate is wanted for (years for an annual rate,
    fractions of the period for a period rate): the rate at which the present values sum to zero. Bisection."""
    def npv(rate):
        return sum(a / (1 + rate) ** t for t, a in cash)
    lo, hi = -0.99, 10.0
    if npv(lo) * npv(hi) > 0:
        return float("nan")
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def modified_dietz(v: pd.DataFrame, start, end) -> tuple[float, float, float, float]:
    """(return, opening value, net flows, day-weighted flows) for one sub-period, valued at both ends."""
    p = v[(v.price_date >= start) & (v.price_date <= end)]
    begin = float(p.open_value.iloc[0])
    end_v = float(p.close_value.iloc[-1])
    t0 = pd.Timestamp(p.price_date.iloc[0]) - pd.Timedelta(days=1)      # valuation point before the first day
    t1 = pd.Timestamp(p.price_date.iloc[-1])
    span = (t1 - t0).days
    fl = p[p.flow != 0]
    weighted = float(sum(f * (t1 - pd.Timestamp(d)).days / span for d, f in zip(fl.price_date, fl.flow)))
    net = float(fl.flow.sum())
    return (end_v - begin - net) / (begin + weighted), begin, net, weighted


def monthly_dietz(v: pd.DataFrame) -> pd.DataFrame:
    v = v.assign(month_start=pd.to_datetime(v.price_date).dt.to_period("M").dt.start_time.dt.date)
    rows = []
    for m, g in v.groupby("month_start"):
        md, begin, net, weighted = modified_dietz(v, g.price_date.min(), g.price_date.max())
        twr = float((1 + g.port_ret).prod() - 1)
        rows.append({"month_start": m, "open_value": begin, "net_flows": net, "weighted_flows": weighted,
                     "close_value": float(g.close_value.iloc[-1]), "md_return": md, "twr_daily": twr,
                     "difference": md - twr, "largest_flow_share": float((g.flow.abs() / g.open_value).max())})
    return pd.DataFrame(rows)


def period_returns(v: pd.DataFrame, md: pd.DataFrame, periods: dict) -> pd.DataFrame:
    """periods: label -> start date. TWR (daily and chained Modified Dietz), one-period Modified Dietz, and MWR."""
    rows = []
    last = v.price_date.max()
    for label, start in periods.items():
        p = v[v.price_date >= start]
        if p.empty:
            continue
        begin, end_v = float(p.open_value.iloc[0]), float(p.close_value.iloc[-1])
        t0 = pd.Timestamp(p.price_date.iloc[0]) - pd.Timedelta(days=1)
        years = (pd.Timestamp(last) - t0).days / 365
        fl = p[p.flow != 0]
        span = (pd.Timestamp(last) - t0).days
        # investor view: money paid in is negative, money taken out and the closing value are positive.
        # Solved for the rate over the whole period (time in fractions of the period), then annualised.
        cash = [(0.0, -begin)] + [((pd.Timestamp(d) - t0).days / span, -f) for d, f in zip(fl.price_date, fl.flow)]
        cash.append((1.0, end_v))
        mwr_period = irr(cash)
        mw = md[md.month_start >= pd.Timestamp(start).to_period("M").start_time.date()]
        md_one, _, net, _ = modified_dietz(v, p.price_date.iloc[0], p.price_date.iloc[-1])
        twr = float((1 + p.port_ret).prod() - 1)
        rows.append({"period": label, "start_date": p.price_date.iloc[0], "end_date": last, "open_value": begin,
                     "net_flows": net, "gain": end_v - begin - net, "close_value": end_v,
                     "twr_daily": twr, "twr_modified_dietz": float((1 + mw.md_return).prod() - 1),
                     "modified_dietz_one_period": md_one,
                     "mwr_period": mwr_period,
                     "mwr_annualised": (1 + mwr_period) ** (1 / years) - 1 if years > 1 else None,
                     "twr_annualised": (1 + twr) ** (1 / years) - 1 if years > 1 else None,
                     "timing_effect": mwr_period - twr})
    return pd.DataFrame(rows)
