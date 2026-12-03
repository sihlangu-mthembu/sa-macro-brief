"""Pull free, key-less data: Yahoo Finance (markets), ECB via Frankfurter (rand fallback),
the South African Reserve Bank web API (policy rates, CPI, bond yields) and news RSS feeds.
Every fetch is retried and failures are recorded, never raised, so one bad source can't
stop the brief."""
from __future__ import annotations

import datetime as dt
import re
import time
from email.utils import parsedate_to_datetime

import numpy as np
import pandas as pd
import requests

from . import config

UA = {"User-Agent": "Mozilla/5.0 (sa-macro-brief; +https://github.com/sihlangu-mthembu/sa-macro-brief)"}
SAST = dt.timezone(dt.timedelta(hours=2))


def _get(url, *, params=None, tries=4, timeout=25):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except requests.RequestException as e:  # network blip
            last = type(e).__name__
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{url.split('?')[0]}: {last}")


# ---------------------------------------------------------------- markets
def fetch_markets(errors: list[str]) -> pd.DataFrame:
    """Daily closes for ~13 months, one column per key in config.MARKETS."""
    import yfinance as yf

    cols = {}
    for key, label, ticker, *_ in config.MARKETS:
        s = None
        for attempt in range(3):
            try:
                start = (dt.date.today() - dt.timedelta(days=400)).isoformat()
                h = yf.Ticker(ticker).history(start=start, interval="1d", auto_adjust=False)
                if not h.empty:
                    s = h["Close"].dropna()
                    s.index = pd.to_datetime(s.index.date)
                    break
            except Exception as e:  # yfinance raises many types
                err = type(e).__name__
            time.sleep(2 * (attempt + 1))
        if s is None or s.empty:
            errors.append(f"Yahoo Finance: no data for {label} ({ticker})")
            continue
        s = s[~s.index.duplicated(keep="last")]
        s, dropped = clean_series(s)
        if dropped:
            errors.append(f"{label}: removed {dropped} bad price tick(s) from Yahoo data")
        cols[key] = s
    df = pd.DataFrame(cols).sort_index()
    df.index.name = "date"
    return df


def clean_series(s: pd.Series, jump: float = 0.25):
    """Drop non-positive prices and one-day spikes that fully reverse the next day
    (a classic bad tick in free data). Returns (clean series, number dropped)."""
    n0 = len(s)
    s = s[s > 0]
    r = np.log(s)
    prev, nxt = r - r.shift(1), r.shift(-1) - r
    spike = (prev.abs() > jump) & (nxt.abs() > jump) & (np.sign(prev) != np.sign(nxt))
    s = s[~spike.fillna(False)]
    return s, n0 - len(s)


def fetch_ecb_fx(start: dt.date, errors: list[str]) -> pd.DataFrame:
    """ECB reference rates, rand per USD/EUR/GBP (fallback and cross-check)."""
    try:
        r = _get(f"{config.FRANKFURTER_URL}/{start.isoformat()}..", params={"from": "ZAR", "to": "USD,EUR,GBP"})
        rates = r.json()["rates"]
    except Exception as e:
        errors.append(f"ECB/Frankfurter FX: {e}")
        return pd.DataFrame()
    rows = {pd.Timestamp(d): {k: 1 / v[c] for k, c in config.ECB_FX.items() if v.get(c)} for d, v in rates.items()}
    df = pd.DataFrame.from_dict(rows, orient="index").sort_index()
    df.index.name = "date"
    return df


# ---------------------------------------------------------------- SARB
def fetch_sarb(errors: list[str]) -> list[dict]:
    try:
        items = _get(config.SARB_URL).json()
    except Exception as e:
        errors.append(f"SARB web API: {e}")
        return []
    out = []
    for it in items:
        low = {k.lower(): v for k, v in it.items()}
        try:
            value = float(low.get("value"))
        except (TypeError, ValueError):
            continue
        name = str(low.get("name", "")).strip()
        date = str(low.get("date", ""))[:10]
        out.append({
            "name": name,
            "value": value,
            "date": date,
            "section": str(low.get("sectionname") or "").strip(),
            "code": str(low.get("timeseriescode") or "").strip(),
            "unit": "index" if "index" in name.lower() or "effective" in name.lower()
                    else ("R" if name.lower().startswith("rand per") else "%"),
        })
    if not out:
        errors.append("SARB web API: empty response")
    return out


# ---------------------------------------------------------------- news
def _tags(title: str) -> list[str]:
    t = title.lower()
    return [tag for tag, words in config.NEWS_TAGS.items()
            if any(re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", t) for w in words)]


STOP = set("the a an and or of to in for on with as at by from its it is are be will that this than into over after amid new says said".split())


def _words(title: str) -> set:
    t = re.sub(r"['’]s\b", "", title.lower())
    t = re.sub(r"\bsouth african?\b|\bsa\b", "southafrica", t)
    return {w for w in re.findall(r"[a-z0-9]+", t) if w not in STOP and len(w) > 1}


def is_duplicate(title: str, seen: list) -> bool:
    """Same story if most of the shorter headline's key words appear in an earlier one."""
    a = _words(title)
    for b in seen:
        small = min(len(a), len(b))
        if small >= 3 and len(a & b) / small >= config.DUPLICATE_OVERLAP:
            return True
    return False


def excluded(title: str, source: str = "") -> bool:
    text = f"{title} {source}"
    return any(re.search(rx, title.strip(), re.I) or re.search(rx, text, re.I) for rx in config.NEWS_EXCLUDE)


def fetch_news(now: dt.datetime, errors: list[str], hours: int = 36) -> list[dict]:
    import feedparser

    seen, out, dropped = [], [], 0
    for source, url in config.NEWS_FEEDS:
        try:
            feed = feedparser.parse(_get(url).content)
        except Exception as e:
            errors.append(f"News feed {source}: {e}")
            continue
        for e in feed.entries[:60]:
            title = re.sub(r"\s+", " ", e.get("title", "")).strip()
            src = source
            if source == "Google News" and " - " in title:  # "Headline - Publisher"
                title, src = title.rsplit(" - ", 1)
            try:
                ts = parsedate_to_datetime(e.get("published") or e.get("updated")).astimezone(SAST)
            except Exception:
                continue
            if (now - ts).total_seconds() > hours * 3600 or not title:
                continue
            if excluded(title, src) or is_duplicate(title, seen):
                dropped += 1
                continue
            seen.append(_words(title))
            out.append({"published": ts, "source": src, "title": title,
                        "link": e.get("link", ""), "tags": _tags(title)})
    # tagged (relevant) stories first, then newest
    out.sort(key=lambda x: (len(x["tags"]) == 0, -x["published"].timestamp()))
    print(f"  news: kept {len(out)}, dropped {dropped} (off-topic or duplicate)")
    return out[: config.MAX_HEADLINES]
