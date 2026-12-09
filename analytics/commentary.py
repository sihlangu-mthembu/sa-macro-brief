"""Monthly client commentary: an LLM drafts it, code checks every sentence against the gold tables.

The model only sees numbers the SQL has already computed. Each sentence it writes is then checked:
  * every number must equal a fact (to the decimals shown) AND the sentence must name that fact
    ("fund", "benchmark", "SA equity", "tracking error"...), so a right number on the wrong thing fails;
  * "outperformed / lagged" must match the sign of the active return for the period the sentence names;
  * "added / detracted" next to an asset class must match the sign of that class's effect.
Sentences that fail are removed and listed with the reason. If no AI key is set, or the call fails,
a rule-based commentary is written from the same facts, so the report always goes out.
"""
from __future__ import annotations

import json
import os
import re
import time

import pandas as pd

from . import config
from .engine import linked

PERIOD_WORDS = {
    "month": [r"\bin (?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
              r"\bthe month\b", r"\bthis month\b", r"\bmonthly\b", r"\bfor the month\b", r"\bover the month\b"],
    "ytd": [r"\bytd\b", r"year[- ]to[- ]date", r"\bso far this year\b", r"\bthis year\b"],
    "1y": [r"\b(?:one|1)[- ]year\b", r"\b12[- ]months?\b", r"\bover the (?:past|last) year\b"],
    "si": [r"since inception"],
}
POS = r"\b(outperform\w*|ahead of|beat|exceed\w*)\b"
NEG = r"\b(underperform\w*|lag\w*|behind|trail\w*|short of)\b"
ADD = r"\b(add\w*|contribut\w* positively|helped|boost\w*|positive contribut\w*|drove|driv(?:e|es|ing|en)|tailwinds?|bright spots?|standout|best[- ]perform\w*|lift\w*)\b"
# numbers written in words can't be checked against the data, so they aren't allowed next to a unit
WORD_NUM = re.compile(r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|"
                      r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|half|quarter)\b[\w\s-]{0,12}?"
                      r"\b(?:percent|per cent|percentage points?|basis points)\b", re.I)
SUB = r"\b(detract\w*|cost|hurt|drag\w*|subtract\w*|negative contribut\w*|weigh\w*|headwinds?|weak spots?|laggards?|worst[- ]perform\w*)\b"
NEGATION = r"\b(not|n't|never|no|failed to|without)\b(?:\s+\w+){0,2}\s+"

# ---- claims with no number in them (added 10 Dec): the checker above governs numbers, so a vague story could pass.
# A forecast or advice: the facts describe the past only.
FORECAST = re.compile(r"\b(will|expect\w*|likely to|should|(?:may|could|might) (?:continue|remain|benefit|recover|improve|"
                      r"outperform|underperform|rise|fall|rally)|consider\w*|going forward|outlook|"
                      r"forecast\w*|we (?:recommend|suggest|believe|anticipate)|recommend\w*|poised|set to)\b", re.I)
# Markets, sectors and drivers a writer might reach for. Any of these must be something the facts name.
SUBJECTS = [r"offshore bonds?", r"global bonds?", r"inflation[- ]linked", r"money market", r"hedge funds?",
            r"private equity", r"infrastructure", r"emerging markets?", r"us equit(?:y|ies)", r"global equit(?:y|ies)",
            r"listed property", r"property", r"bonds?", r"equit(?:y|ies)", r"commodit(?:y|ies)", r"cash", r"gold",
            r"platinum", r"oil", r"brent", r"mining", r"miners", r"banks?", r"financials", r"resources", r"industrials",
            r"tech(?:nology)? (?:stocks|shares)", r"naspers", r"prosus", r"rand", r"dollar", r"usd/zar",
            r"interest rates?", r"rate (?:cuts?|hikes?)", r"the fed", r"federal reserve", r"sarb", r"reserve bank",
            r"inflation", r"tariffs?", r"china", r"sentiment", r"geopolitic\w*", r"elections?", r"yields?",
            r"(?:global |local |world |equity |share |stock )?markets?", r"jse", r"top 40", r"all share", r"s&p",
            r"nasdaq", r"investors?", r"risk appetite", r"earnings", r"profits?", r"demand", r"econom\w*",
            r"growth", r"gdp", r"load[- ]?shedding", r"eskom", r"budget", r"policy"]
SUBJECT_RE = re.compile(r"\b(" + "|".join(SUBJECTS) + r")\b", re.I)
ALIASES = {"gold": "commodities", "commodity": "commodities", "equities": "equity", "bond": "bonds"}
# An explanation of a result must point at something in the facts (an asset class or an attribution effect).
CAUSE = re.compile(r"\b(due to|driven by|because of|because|thanks to|on the back of|owing to|amid|reflecting|"
                   r"as a result of|led by|supported by|helped by|fuell?ed by|weighed (?:on|down) by|coming from)\b", re.I)
EFFECT_WORDS = r"\b(allocation|selection|interaction|overweight|underweight|exposure|positioning|weights?)\b"
SUPER_POS = re.compile(r"\b((?:biggest|largest|main|leading|top|strongest|greatest|key)\s+(?:positive\s+)?"
                       r"(?:contributor|driver|source of (?:return|performance)|performer)|best[- ]perform\w*|standout)\b", re.I)
SUPER_NEG = re.compile(r"\b((?:biggest|largest|main|worst|key)\s+(?:detractor|drag|negative contributor|performer)|"
                       r"worst[- ]perform\w*|weakest)\b", re.I)
STOP = {"of", "the", "and", "for", "to", "in", "on", "at", "by", "with", "number", "largest", "single",
        "underlying", "portfolio", "portfolios", "limit", "limits", "fund mandate"}
MONTHS = r"january|february|march|april|may|june|july|august|september|october|november|december"


def pct(x, d=2):
    return f"{x * 100:.{d}f}%"


def facts_for(engine) -> dict:
    """Facts for the latest complete month (and the year to its end), straight from the gold tables."""
    mon = engine.df("SELECT * FROM gold_returns_monthly ORDER BY month_start")
    mon["month_start"] = pd.to_datetime(mon.month_start)
    mon["last_date"] = pd.to_datetime(mon.last_date)
    # a month is complete if a later month exists
    done = mon.iloc[:-1] if len(mon) > 1 else mon
    m = done.iloc[-1]
    year = done[done.month_start.dt.year == m.month_start.year]
    one_y = done.tail(12)

    def comp(s):
        return float((1 + s).prod() - 1)

    attr = engine.df("SELECT * FROM gold_attribution_monthly ORDER BY month_start, asset_class")
    attr["month_start"] = pd.to_datetime(attr.month_start).dt.date
    month_attr = attr[attr.month_start == m.month_start.date()].set_index("asset_class")
    ytd_attr = linked(attr[attr.month_start <= m.month_start.date()], f"{m.month_start.year}-01-01").set_index("asset_class")
    risk = engine.df("SELECT * FROM gold_risk").set_index("window_name")
    comp_latest = engine.df("SELECT rule_name, kind, status, exposure, limit_value FROM gold_compliance_daily "
                            "WHERE unit = 'pct' AND price_date = (SELECT MAX(price_date) FROM gold_compliance_daily "
                            f"WHERE price_date <= DATE '{m.last_date.date()}')")
    month_name = m.month_start.strftime("%B %Y")

    F = []

    def add(fid, label, value, keys, unit="%", period=None):
        F.append({"id": fid, "label": label, "value": float(value), "keys": keys, "unit": unit, "period": period})

    for per, (pr, br) in {"month": (m.port_ret, m.bench_ret), "ytd": (comp(year.port_ret), comp(year.bench_ret)),
                          "1y": (comp(one_y.port_ret), comp(one_y.bench_ret))}.items():
        name = {"month": month_name, "ytd": f"year to end {m.month_start.strftime('%B')}", "1y": "12 months"}[per]
        add(f"fund_{per}", f"Fund return, {name}", pr, ["fund", "portfolio"], period=per)
        add(f"bench_{per}", f"Benchmark return, {name}", br, ["benchmark"], period=per)
        add(f"active_{per}", f"Active return (fund minus benchmark), {name}", pr - br,
            ["active", "relative", "outperform", "underperform", "ahead", "behind", "lag", "trail", "fund", "benchmark"],
            unit="pp", period=per)
    for scope, tab in (("month", month_attr), ("ytd", ytd_attr)):
        for ac, r in tab.iterrows():
            for eff in ("allocation", "selection", "total_effect"):
                if abs(r[eff]) < 5e-5:
                    continue
                words = {"allocation": "asset allocation", "selection": "selection", "total_effect": "total contribution"}[eff]
                add(f"{eff}_{scope}_{ac}", f"{ac} {words} effect, {month_name if scope == 'month' else 'year to date'}",
                    r[eff], [ac.lower()] + ([ac.split()[-1].lower()] if " " in ac else []), unit="pp", period=scope)
    for w, key in (("1 year", "1y"), ("Since inception", "si")):
        if w in risk.index:
            add(f"te_{key}", f"Tracking error ({w}, annualised)", risk.loc[w, "tracking_error"], ["tracking error"], period=key)
            add(f"vol_{key}", f"Fund volatility ({w}, annualised)", risk.loc[w, "port_vol"], ["volatility"], period=key)
            add(f"mdd_{key}", f"Maximum drawdown ({w})", risk.loc[w, "max_drawdown"], ["drawdown"], period=key)
    for _, r in comp_latest.iterrows():
        kind = "minimum" if r.kind == "min" else "maximum"
        add(f"limit_{r.rule_name}", f"{r.rule_name}: exposure {pct(r.exposure, 1)} vs {kind} {pct(r.limit_value, 0)} "
            f"({r.status})", r.exposure, [w.lower() for w in re.findall(r"[A-Za-z]+", r.rule_name)[:2]])
        add(f"limitv_{r.rule_name}", f"{r.rule_name} limit", r.limit_value, [w.lower() for w in re.findall(r"[A-Za-z]+", r.rule_name)[:2]])
    return {"month": month_name, "facts": F, "compliance": comp_latest.to_dict("records")}


# ------------------------------------------------------------------ checking
NUM = re.compile(r"([-+−]?\d+(?:\.\d+)?)\s*(%|percentage points?|pp\b|bps\b|basis points|per ?cent\b)", re.I)
# decimals written without a unit, e.g. "(allocation -0.04, selection +0.13)": read as percentage points
BARE = re.compile(r"(?<![\w.])([-+−]?\d+\.\d+)(?!\s*(?:%|percentage|pp\b|bps\b|basis|per ?cent)|\d)", re.I)


def _period_named(sentence: str) -> str | None:
    """The period the sentence names explicitly, or None."""
    s = sentence.lower()
    for per, pats in PERIOD_WORDS.items():
        if any(re.search(p, s) for p in pats):
            return per
    return None


def _period_of(sentence: str) -> str:
    return _period_named(sentence) or "month"


def check_sentence(sentence: str, facts: list[dict]) -> str | None:
    """None if the sentence is supported by the facts, otherwise the reason it fails."""
    s = sentence.lower()
    if WORD_NUM.search(sentence):
        return "a number is written in words, so it can't be checked; use digits"
    if FORECAST.search(sentence):
        return "makes a forecast or recommendation; the facts only describe what happened"
    keys = {k for f in facts for k in f["keys"]}
    for m in SUBJECT_RE.finditer(s):
        term = m.group(1).lower()
        term = ALIASES.get(term, term)
        if not any(term in k for k in keys):
            return f"names {m.group(1)!r}, which isn't in the facts"
    # the month and year named must be the reporting month (a year-to-date line may name the year)
    rep = next((f.get("label", "").split(", ")[-1].lower() for f in facts if f["id"] == "fund_month" and ", " in f.get("label", "")), None)
    if rep:
        rep_month, rep_year = rep.split()[0], rep.split()[-1]
        for mm in re.finditer(rf"\b({MONTHS})\b(?:\s+(\d{{4}}))?", s):
            if mm.group(1) == "may" and not mm.group(2):
                continue  # "may" is usually the verb
            if mm.group(1) != rep_month and not re.search(r"\b(end|since|from|between|until)\s+$", s[:mm.start()]):
                return f"names {mm.group(1).title()}, but this report covers {rep.title()}"
            if mm.group(2) and mm.group(2) != rep_year:
                return f"names {mm.group(1).title()} {mm.group(2)}, but this report covers {rep.title()}"
    # where the sentence names several things, each number belongs to the nearest one before it
    subj = {k for k in keys if k not in STOP and len(k) > 1}
    spots = sorted({(m.start(), m.end(), k) for k in subj for m in re.finditer(rf"\b{re.escape(k)}\b", s)})
    named_period = _period_named(sentence)
    found = [(m.group(1), m.group(2), m.start()) for m in NUM.finditer(sentence)] + \
            [(m.group(1), "pp", m.start()) for m in BARE.finditer(sentence)]
    for raw, unit, at in found:
        v = float(raw.replace("−", "-"))
        if unit.lower().startswith(("bps", "basis")):
            v = v / 100
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        tol = 0.5 * 10 ** -decimals + 1e-9
        hits = [f for f in facts if abs(abs(f["value"] * 100) - abs(v)) <= tol]
        if not hits:
            return f"{raw}{'%' if unit == '%' else ' ' + unit} is not in the data"
        if not any(any(k in s for k in f["keys"]) for f in hits):
            return f"{raw} is in the data but not for what this sentence describes"
        before = [sp for sp in spots if sp[1] <= at]
        if at >= 0 and before:
            near_end = max(sp[1] for sp in before)
            near = [sp[2] for sp in before if sp[1] == near_end]
            # "-0.16% for the benchmark": a subject straight after the number counts too
            tail = s[at + len(raw):]
            gap = re.match(r"\s*(?:%|pp\b|bps\b|percentage points?|basis points|per ?cent)?\s*(?:for|of|from)\s+(?:the\s+)?", tail)
            after = [sp[2] for sp in spots if gap and sp[0] == at + len(raw) + gap.end()]
            if not any(k in f["keys"] for f in hits for k in near + after):
                return f"{raw} is the figure for something else, not {near[0]}"
        named = [f for f in hits if any(k in s for k in f["keys"])]
        if v < 0 and not any(f["value"] < 0 for f in named):
            return f"{raw} has the wrong sign"
        # the number must belong to the period the sentence names (a year-to-date figure can't be "this month")
        dated = [f for f in named if f.get("period")]
        if named_period and dated and not any(f["period"] == named_period for f in dated):
            return f"{raw} is the {dated[0]['period']} figure, but the sentence says {named_period}"
    per = _period_of(sentence)
    active = next((f["value"] for f in facts if f["id"] == f"active_{per}"), None)
    pos, neg = re.search(POS, s), re.search(NEG, s) and not re.search(POS, s)
    if re.search(NEGATION + POS, s):       # "did not outperform" is a claim that it lagged
        pos, neg = None, True
    elif re.search(NEGATION + NEG, s):     # "did not lag" is a claim that it kept up or beat
        pos, neg = True, None
    if active is not None and pos and active < 0:
        return f"says the fund beat the benchmark, but it lagged ({per})"
    if active is not None and neg and active > 0:
        return f"says the fund lagged, but it outperformed ({per})"
    scope = "ytd" if per in ("ytd", "1y", "si") else "month"
    effects = [f for f in facts if f["id"].startswith(f"total_effect_{scope}_")]
    starts = sorted((s.find(f["keys"][0]), f) for f in effects if f["keys"][0] in s)
    for n, (pos, f) in enumerate(starts):
        if True:
            # the claim about this asset class runs until the next asset class is named
            end = starts[n + 1][0] if n + 1 < len(starts) else len(s)
            clause = s[pos:end]
            add, sub = re.search(ADD, clause), re.search(SUB, clause)
            if re.search(NEGATION + ADD, clause):
                add, sub = None, True
            elif re.search(NEGATION + SUB, clause):
                add, sub = True, None
            if add and f["value"] < 0:
                return f"says {f['keys'][0]} added, but it detracted"
            if sub and f["value"] > 0:
                return f"says {f['keys'][0]} detracted, but it added"
    # limit language: "exceeds / breaches / over its limit" must match a WARN or BREACH, not a passing rule
    limits = [f for f in facts if f["id"].startswith("limit_") and any(k in s for k in f["keys"])]
    if limits and re.search(r"\b(exceed\w*|breach\w*|over (?:its|the) limit|above (?:its|the) limit|outside)\b", s) \
            and all(f["label"].endswith("(PASS)") for f in limits):
        return "implies a limit breach, but every limit it names passed"
    # an explanation must rest on the facts, not on a story ("driven by favourable market conditions")
    for m in CAUSE.finditer(s):
        reason = re.split(r"[.;,]", s[m.end():], maxsplit=1)[0]
        if not (re.search(EFFECT_WORDS, reason) or any(k in reason for k in keys)):
            return f"explains the result with something that isn't in the facts ({m.group(1)} ...{reason.strip()[:40]})"
    # "the biggest contributor / detractor" must be the asset class the data says it is
    named_eff = [f for pos, f in starts]
    if named_eff and effects:
        subject = named_eff[0]
        if SUPER_POS.search(s):
            top = max(effects, key=lambda f: f["value"])
            if subject["id"] != top["id"]:
                return f"says {subject['keys'][0]} was the biggest contributor, but it was {top['keys'][0]} ({scope})"
        if SUPER_NEG.search(s):
            low = min(effects, key=lambda f: f["value"])
            if subject["id"] != low["id"]:
                return f"says {subject['keys'][0]} was the biggest detractor, but it was {low['keys'][0]} ({scope})"
    return None


def verify(draft: dict, facts: list[dict]) -> tuple[dict, list[dict]]:
    kept, removed = {}, []
    for section, lines in draft.items():
        if section == "headline":
            lines = [lines]
        if not isinstance(lines, list):
            continue
        ok = []
        for line in lines:
            if not str(line or "").strip():
                continue
            why = check_sentence(str(line), facts)
            (removed.append({"section": section, "text": line, "reason": why}) if why else ok.append(line))
        kept[section] = ok[0] if section == "headline" and ok else ok if section != "headline" else ""
    return kept, removed


# ------------------------------------------------------------------ drafting
SYSTEM = ("You are a performance analyst at an independent investment analytics firm in South Africa. You write the "
          "monthly commentary for a client's fund report. Use ONLY the facts given and copy numbers exactly as given "
          "(percentages to 2 decimals). Name what each number is (fund, benchmark, the asset class, tracking error). "
          "Name the period in every sentence (e.g. 'in November 2026', 'year to date'). Say outperformed only if the "
          "active return is positive. Some limits are minimums (the fund must hold AT LEAST that much); never say a "
          "limit is exceeded or breached unless its status is WARN or BREACH. Use separate sentences for asset classes "
          "that added and ones that detracted. Explain results only through the asset classes and the allocation and "
          "selection effects given; name no other markets, sectors or causes. Call something the biggest contributor "
          "or detractor only if the facts show it. No forecasts, no advice, no market stories that are not in the facts. "
          "South African English. Reply with JSON only.")
SCHEMA = ('{"headline": "one sentence, max 20 words", "performance": ["2 sentences: fund vs benchmark for the month and '
          'year to date"], "attribution": ["2-3 sentences: which asset classes added or detracted and whether through '
          'allocation or selection"], "risk_and_compliance": ["1-2 sentences: tracking error, drawdown and any '
          'Regulation 28 or mandate limit near or over its limit"]}')
PROVIDERS = [("GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b", "Groq"),
             ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
              "gemini-flash-latest", "Google Gemini")]


def fact_sheet(f: dict) -> str:
    lines = [f"FUND: {config.FUND_NAME} vs {config.BENCHMARK_NAME}. REPORTING MONTH: {f['month']}."]
    for x in f["facts"]:
        if x["id"].startswith("limitv_"):
            continue
        val = pct(x["value"]) if x["unit"] == "%" else f"{x['value'] * 100:+.2f} percentage points"
        lines.append(f"- {x['label']}: {val}")
    return "\n".join(lines)


def rule_based(f: dict) -> dict:
    by = {x["id"]: x["value"] for x in f["facts"]}
    m, mon = by["active_month"], f["month"]
    month_eff = sorted([(x["value"], x["label"].split(" total")[0]) for x in f["facts"]
                        if x["id"].startswith("total_effect_month_")])
    out = {"headline": f"The fund {'outperformed' if m > 0 else 'lagged'} its benchmark in {mon}.",
           "performance": [f"In {mon} the fund returned {pct(by['fund_month'])} against the benchmark's {pct(by['bench_month'])}.",
                           f"Year to date the fund returned {pct(by['fund_ytd'])} and the benchmark {pct(by['bench_ytd'])}."],
           "attribution": [], "risk_and_compliance": []}
    if month_eff:
        lo, hi = month_eff[0], month_eff[-1]
        if hi[0] > 0:
            out["attribution"].append(f"In {mon} {hi[1]} added {hi[0] * 100:.2f} percentage points.")
        if lo[0] < 0:
            out["attribution"].append(f"In {mon} {lo[1]} detracted {abs(lo[0]) * 100:.2f} percentage points.")
    if "te_1y" in by:
        out["risk_and_compliance"].append(f"Over one year the tracking error was {pct(by['te_1y'])}.")
    flagged = [c for c in f["compliance"] if c["status"] != "PASS"]
    out["risk_and_compliance"].append(
        "In " + mon + " all Regulation 28 and mandate limits passed." if not flagged else
        "In " + mon + " limits to review: " + "; ".join(f"{c['rule_name']} {c['status']}" for c in flagged) + ".")
    return out


def draft(f: dict) -> tuple[dict, str]:
    import requests
    prov = next(((k, u, m, l) for k, u, m, l in PROVIDERS if os.environ.get(k)), None)
    if not prov:
        return rule_based(f), "rule-based (no AI key set)"
    key, url, model, label = prov
    body = {"model": model, "temperature": 0.2, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": fact_sheet(f) + "\n\nReturn exactly this JSON:\n" + SCHEMA}]}
    if label == "Groq":
        body["reasoning_effort"] = "low"
    for attempt in range(3):
        try:
            r = requests.post(url, json=body, headers={"Authorization": f"Bearer {os.environ[key]}"}, timeout=90)
            if r.status_code == 200:
                text = r.json()["choices"][0]["message"]["content"]
                return json.loads(text[text.find("{"): text.rfind("}") + 1]), f"AI ({model} via {label}), checked by code"
        except Exception:
            pass
        time.sleep(3 * (attempt + 1))
    return rule_based(f), "rule-based (AI call failed)"


def write(engine) -> dict:
    f = facts_for(engine)
    raw, source = draft(f)
    kept, removed = verify(raw, f["facts"])
    if not kept.get("headline") or not kept.get("performance"):
        kept, removed2 = verify(rule_based(f), f["facts"])
        source += " → rule-based fallback (too much removed)"
        removed += removed2
    return {"month": f["month"], "source": source, "commentary": kept, "removed": removed, "facts": f["facts"],
            "compliance": f["compliance"]}
