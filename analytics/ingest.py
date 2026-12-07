"""Bronze layer: land raw daily prices exactly as received, with when and where they came from.

Raw files stay out of git (they are Yahoo Finance data); only derived gold tables and reports are committed.
`--synthetic` writes deterministic fake prices so the whole pipeline and its tests run offline.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

BRONZE = Path("lake/bronze")


def fetch_yahoo(start: str, errors: list[str]) -> pd.DataFrame:
    import yfinance as yf
    rows = []
    for iid, name, ticker, *_ in config.INSTRUMENTS:
        if not ticker:
            continue
        h = None
        for attempt in range(3):
            try:
                # auto_adjust: prices include reinvested distributions, so returns are total returns
                h = yf.Ticker(ticker).history(start=start, interval="1d", auto_adjust=True)
                if not h.empty:
                    break
            except Exception:
                pass
            time.sleep(2 * (attempt + 1))
        if h is None or h.empty:
            errors.append(f"no data for {ticker}")
            continue
        for d, px in h["Close"].dropna().items():
            rows.append({"price_date": d.date(), "instrument_id": iid, "ticker": ticker, "close": float(px)})
    return pd.DataFrame(rows)


def synthetic(start: str, end: str | None = None, seed: int = 7) -> pd.DataFrame:
    """Deterministic prices with realistic drift and volatility, plus two planted data errors for the checks."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end or dt.date.today())
    params = {"STXIND": (.10, .18), "STXFIN": (.12, .20), "STXRES": (.15, .30), "STX40": (.11, .17),
              "CSPROP": (.09, .20), "STXPRO": (.08, .21), "STXGOV": (.09, .07), "STXILB": (.07, .05),
              "STX500": (.14, .16), "STXWDM": (.12, .14), "GLD": (.18, .16)}
    rows = []
    for iid, (mu, sig) in params.items():
        r = rng.normal(mu / 252, sig / np.sqrt(252), len(days))
        px = 100 * np.exp(np.cumsum(r))
        for d, p in zip(days, px):
            rows.append({"price_date": d.date(), "instrument_id": iid, "ticker": iid + ".JO", "close": float(p)})
    df = pd.DataFrame(rows)
    # planted problems the silver layer must catch: a one-day bad tick and a missing day
    bad = df[(df.instrument_id == "STXRES")].index[40]
    df.loc[bad, "close"] *= 10
    df = df.drop(df[(df.instrument_id == "CSPROP")].index[60])
    return df


def land(df: pd.DataFrame, source: str, errors: list[str]) -> dict:
    BRONZE.mkdir(parents=True, exist_ok=True)
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    df = df.assign(source=source, loaded_at=run_id)
    path = BRONZE / "prices.parquet"
    df.to_parquet(path, index=False)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    meta = {"run_id": run_id, "source": source, "rows": len(df), "instruments": int(df.instrument_id.nunique()),
            "min_date": str(df.price_date.min()), "max_date": str(df.price_date.max()), "sha256": digest,
            "errors": errors}
    (BRONZE / "manifest.json").write_text(json.dumps(meta, indent=1))
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--end")
    a = ap.parse_args(argv)
    errors: list[str] = []
    if a.synthetic:
        df, source = synthetic(config.INCEPTION, a.end), "synthetic (seed 7)"
    else:
        start = (pd.Timestamp(config.INCEPTION) - pd.Timedelta(days=10)).date().isoformat()
        df, source = fetch_yahoo(start, errors), "Yahoo Finance (total-return close)"
        if df.empty:
            raise SystemExit("No prices fetched: " + "; ".join(errors))
    meta = land(df, source, errors)
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
