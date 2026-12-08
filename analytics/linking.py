"""Linking single-period attribution effects over several months.

Monthly Brinson-Fachler effects add up to each month's arithmetic active return, but monthly returns compound,
so effects summed over months do not add up to the period's active return. A linking method rescales each
month's effects so they do. Three standard methods are implemented; all three add up exactly, and they differ
in how the compounding residual is shared between months:

* Carino (1999): log-based smoothing, k_t / K with k = (ln(1+Rp) - ln(1+Rb)) / (Rp - Rb).
* Menchero (2000): a constant scaling M plus a small correction per month (alpha_t), chosen so the
  adjustment is as even as possible across months.
* GRAP (1997) / Frongello (2002): each month's effects are grown by the fund's return before it and the
  benchmark's return after it. Exact by construction, but order-dependent.

config.LINKING_METHOD picks the one reported as the headline; the others are reported beside it so a
reviewer can see whether the choice of method matters.
"""
from __future__ import annotations

import math

import pandas as pd

METHODS = ("carino", "menchero", "grap")
EFFECTS = ("allocation", "selection", "interaction")


def _totals(monthly: pd.DataFrame, start: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    m = monthly[monthly.month_start >= pd.Timestamp(start).to_period("M").start_time.date()]
    tot = m.groupby("month_start")[["rp_total", "rb_total"]].first().sort_index()
    return m, tot


def factors(tot: pd.DataFrame, method: str) -> dict:
    """Per-month multiplier applied to that month's effects."""
    rp_t, rb_t = tot.rp_total, tot.rb_total
    rp = float((1 + rp_t).prod() - 1)
    rb = float((1 + rb_t).prod() - 1)
    if method == "carino":
        def k(a, b):
            return (math.log1p(a) - math.log1p(b)) / (a - b) if abs(a - b) > 1e-15 else 1 / (1 + a)
        big_k = k(rp, rb)
        return {d: k(r.rp_total, r.rb_total) / big_k for d, r in tot.iterrows()}
    if method == "menchero":
        n = len(tot)
        if abs(rp - rb) > 1e-15:
            big_m = (rp - rb) / (n * ((1 + rp) ** (1 / n) - (1 + rb) ** (1 / n)))
        else:
            big_m = (1 + rp) ** ((n - 1) / n)
        a = rp_t - rb_t
        ssq = float((a ** 2).sum())
        corr = ((rp - rb) - big_m * float(a.sum())) / ssq if ssq > 0 else 0.0
        return {d: big_m + corr * float(a[d]) for d in tot.index}
    if method == "grap":
        out, before = {}, 1.0
        after_all = (1 + rb_t)[::-1].cumprod()[::-1]          # product of (1+Rb) from month t to the end
        for d in tot.index:
            after = float(after_all[d] / (1 + rb_t[d]))        # months strictly after t
            out[d] = before * after
            before *= 1 + float(rp_t[d])
        return out
    raise ValueError(f"unknown linking method {method!r}")


def link(monthly: pd.DataFrame, start: str, method: str = "carino") -> pd.DataFrame:
    """Linked effects by asset class over [start, last month] with one method."""
    m, tot = _totals(monthly, start)
    if m.empty:
        return pd.DataFrame()
    f = factors(tot, method)
    rp = float((1 + tot.rp_total).prod() - 1)
    rb = float((1 + tot.rb_total).prod() - 1)
    rows = []
    for ac, g in m.groupby("asset_class"):
        w = g.month_start.map(f)
        rows.append({"asset_class": ac, **{e: float((g[e] * w).sum()) for e in EFFECTS}})
    out = pd.DataFrame(rows)
    out["total_effect"] = out.allocation + out.selection + out.interaction
    out["port_ret"], out["bench_ret"], out["active_ret"] = rp, rb, rp - rb
    out["method"] = method
    return out


def compare(monthly: pd.DataFrame, start: str) -> pd.DataFrame:
    """One row per asset class and effect, with the linked value under each method and the spread between them."""
    frames = {mth: link(monthly, start, mth) for mth in METHODS}
    if frames["carino"].empty:
        return pd.DataFrame()
    rows = []
    for ac in frames["carino"].asset_class:
        for e in (*EFFECTS, "total_effect"):
            vals = {mth: float(frames[mth].set_index("asset_class").loc[ac, e]) for mth in METHODS}
            rows.append({"asset_class": ac, "effect": e, **vals,
                         "spread": max(vals.values()) - min(vals.values())})
    return pd.DataFrame(rows)
