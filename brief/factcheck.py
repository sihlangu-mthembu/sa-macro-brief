"""Code fact-check for the AI brief.

Every sentence the AI writes is split into clauses. Each clause is tied to the indicators it names
(oil, gold, the rand, the SARB repo rate...). Then:

1. Numbers must belong to a named indicator: its level, or its change over one of the periods.
   A clause that names no indicator may only quote SARB figures or figures from the headlines
   the AI was given (both are saved in data/latest.json, so every number can be traced).
2. Direction words (rises, rebounds, slips, falls...) must match the sign of that indicator's change
   for the period the sentence names ("today", "this month", "year to date"...); with no period
   named, "on the day" is assumed.

A line that fails either test is removed, and the reason is recorded."""
from __future__ import annotations

import re
import unicodedata

PERIODS = [  # (regex, period key); first match wins, most specific first
    (r"year[- ]to[- ]date|\bytd\b|this year|so far in \d{4}", "YTD"),
    (r"over the (past )?year|year[- ]on[- ]year|\by/y\b|12 months|\b1y\b|annual", "1Y"),
    (r"this month|over the month|past month|monthly|\b1m\b|in a month|month[- ](?:on|to)[- ]month", "1M"),
    (r"this week|over the week|past week|weekly|\b1w\b|week[- ](?:on|to)[- ]week", "1W"),
    (r"today|on the day|daily|overnight|\b1d\b|session|yesterday", "1D"),
]
UP = r"ris(?:e|es|ing)|rose|gain(?:s|ed|ing)?|\bup\b|higher|rall(?:y|ies|ied)|rebound(?:s|ed|ing)?|climb(?:s|ed|ing)?|jump(?:s|ed)?|surg(?:e|es|ed|ing)|firm(?:s|ed|er)|strengthen(?:s|ed|ing)?|stronger|advanc(?:e|es|ed)|recover(?:s|ed|y)?|soar(?:s|ed)?|lift(?:s|ed)?|increas(?:e|es|ed)"
DOWN = r"fall(?:s|ing)?|fell|drop(?:s|ped)?|slip(?:s|ped)?|\bdown\b|lower|declin(?:e|es|ed|ing)|slid(?:e|es)?|soft(?:en|ens|ened|er)|weak(?:en|ens|ened|er)|eas(?:e|es|ed|ing)|dip(?:s|ped)?|plung(?:e|es|ed)|tumbl(?:e|es|ed)|retreat(?:s|ed)?|shed(?:s)?|los(?:e|es|t)|slump(?:s|ed)?|decreas(?:e|es|ed)"
ATTRIBUTION = r"according to|\breports?\b|\breported\b|\bsaid\b|\bsays\b|\bheadlines?\b"
PERIOD_WORDS = {"1D": "on the day", "1W": "this week", "1M": "this month", "YTD": "year to date", "1Y": "over the year"}
CLAUSE_SPLIT = r"(?<!\d),|,(?!\d{3})|[;:()]|\bas\b|\band\b|\bbut\b|\bwhile\b|\bwhereas\b|\byet\b|\bdespite\b|\bafter\b|\bwith\b|–|—"

# indicator key -> (regex for its names, sign): sign -1 means "this word moves opposite to the series"
NAMES = {
    "usdzar": [(r"usd/zar|dollar/rand|rand/dollar|r/\$|rand per dollar", 1), (r"\brand\b", -1), (r"\b(?:us )?dollar\b|\bgreenback\b", 1)],
    "eurzar": [(r"eur/zar|euro/rand", 1)],
    "gbpzar": [(r"gbp/zar|pound/rand|sterling", 1)],
    "top40": [(r"\bjse\b|top ?40|satrix", 1)],
    "sp500": [(r"s&p|wall street", 1)],
    "em": [(r"emerging[- ]market", 1)],
    "gold": [(r"\bgold\b", 1)],
    "platinum": [(r"platinum|\bpgms?\b", 1)],
    "brent": [(r"\bbrent\b|\boil\b|crude", 1)],
    "copper": [(r"\bcopper\b", 1)],
    "us10y": [(r"treasury|us yields?|10[- ]year|us bond", 1)],
}
GROUPS = {r"\bmetals?\b|commodit(?:y|ies)": ["gold", "platinum", "copper"]}
SARB = {r"\brepo\b|policy rate": "policy", r"\bprime\b": "prime", r"\bcpi\b|inflation": "cpi", r"\bppi\b": "ppi"}

# numbers, including rand amounts like "R3.52" (a leading R is a currency sign, not part of a word)
NUM = re.compile(r"(?<![A-QS-Za-qs-z\d.])[-+−]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![A-QS-Za-qs-z\d.])[-+−]?\d+(?:\.\d+)?")


NAMED_NUMBERS = r"top ?40|satrix ?40|s&p ?500|10[- ]year|\b(?:r|r20)\d{2,3}\b|\bg7\b|\bg20\b|\bcovid-19\b"


def _nums(text):
    text = re.sub(NAMED_NUMBERS, " ", text, flags=re.I)        # numbers that are part of a name
    out = []
    for m in NUM.finditer(text):
        s = m.group(0).replace(",", "").replace("−", "-")
        try:
            v = float(s)
        except ValueError:
            continue
        tail = text[m.end():m.end() + 3]
        decimals = len(s.split(".")[1]) if "." in s else 0
        out.append((abs(v), "%" in tail[:1] or tail.strip().startswith("pp") or "percent" in text[m.end():m.end() + 9], decimals))
    return out


def _period(text):
    t = text.lower()
    for rx, key in PERIODS:
        if re.search(rx, t):
            return key
    return None


def _direction(text):
    t = text.lower()
    up = bool(re.search(rf"\b(?:{UP})\b", t))
    down = bool(re.search(rf"\b(?:{DOWN})\b", t))
    return 1 if up and not down else -1 if down and not up else 0


def _nearest_direction(text, window=4):
    """Direction of the direction word closest to an indicator name (within `window` words)."""
    t = text.lower()
    words = [(m.start(), m.group(0)) for m in re.finditer(r"[\w/&$-]+", t)]
    names = [i for i, (pos, w) in enumerate(words)
             if any(re.search(rx, " ".join(x for _, x in words[i:i + 2])) and re.search(rx, w + " " + (words[i + 1][1] if i + 1 < len(words) else ""))
                    for pats in NAMES.values() for rx, _ in pats) or any(re.match(rx, w) for rx in GROUPS)]
    best = None
    for i, (_, w) in enumerate(words):
        d = 1 if re.fullmatch(rf"(?:{UP})", w) else -1 if re.fullmatch(rf"(?:{DOWN})", w) else 0
        if not d:
            continue
        dist = min((abs(i - j) for j in names), default=99)
        if dist <= window and (best is None or dist < best[0]):
            best = (dist, d)
    return best[1] if best else 0


def _named(text):
    t = text.lower()
    found = []
    for key, pats in NAMES.items():
        for rx, sign in pats:
            if re.search(rx, t):
                found.append((key, sign))
                break
    for rx, keys in GROUPS.items():
        if re.search(rx, t):
            found += [(k, 1) for k in keys if not any(k == f for f, _ in found)]
    sarb = [v for rx, v in SARB.items() if re.search(rx, t)]
    return found, sarb


class Checker:
    def _why(self, key, sign, d, per):
        """Plain-language reason, e.g. 'says the rand weakened on the day, but USD/ZAR fell 0.6% (rand stronger)'."""
        r = self.ind[key]
        ch = r["chg"][per]
        when = PERIOD_WORDS.get(per, per)
        move = (f"{ch * 100:+.2f} pp" if r["kind"] == "yield" else f"{ch * 100:+.1f}%")
        if key == "usdzar":                              # always explain in rand terms
            return (f"says the rand {'weakened' if d * sign > 0 else 'strengthened'} {when}, but USD/ZAR moved {move} "
                    f"(rand {'stronger' if ch < 0 else 'weaker'})")
        return f"says {r['label']} {'rose' if d * sign > 0 else 'fell'} {when}, but it moved {move}"

    def __init__(self, snap, sarb, headlines):
        self.ind = {r["key"]: r for r in snap}
        self.sarb = {}
        for x in sarb:
            n = x["name"].lower()
            k = "policy" if "policy" in n or "repo" in n else "prime" if "prime" in n else "cpi" if n.startswith("cpi") else "ppi" if n.startswith("ppi") else n
            self.sarb.setdefault(k, x["value"])
        self.sarb_values = [x["value"] for x in sarb]
        self.headline_values = [v for h in headlines for v, _, _ in _nums(h)]
        self.headlines = list(headlines)

    def _headline_says(self, key, series_dir):
        """True if a headline the AI was given says this indicator's series moved in `series_dir`
        (+1 up / -1 down, in the series' own terms, e.g. USD/ZAR up = rand down)."""
        for h in self.headlines:
            for c in re.split(CLAUSE_SPLIT, h, flags=re.I):
                for k, sign in _named(c)[0]:
                    if k == key and _nearest_direction(c) * sign == series_dir:
                        return True
        return False

    @staticmethod
    def _close(x, target, decimals):
        tol = 0.5 * 10 ** (-decimals) + 1e-9          # whatever rounding the writer used
        return abs(x - abs(target)) <= max(tol, abs(target) * 0.001)

    def _matches_indicator(self, x, is_pct, decimals, key):
        r = self.ind.get(key)
        if not r:
            return False
        levels = [r["value"]] + ([r["value"] / 100] if r["unit"] == "ZAc" else [])
        changes = [c * (1 if r["kind"] == "yield" else 100) for c in r["chg"].values() if c is not None]
        if r["kind"] == "yield":
            levels.append(r["value"])
        pool = changes if is_pct else levels + changes
        return any(self._close(x, t, decimals) for t in pool)

    def check_number(self, x, is_pct, decimals, keys, sarb_keys):
        if not is_pct and decimals == 0 and (x <= 12 or 1990 <= x <= 2035):
            return True                                    # counts, "10-year", years
        if keys:
            if any(self._matches_indicator(x, is_pct, decimals, k) for k, _ in keys):
                return True
        for k in sarb_keys:
            if k in self.sarb and self._close(x, self.sarb[k], decimals):
                return True
        if not keys:
            if any(self._close(x, v, decimals) for v in self.sarb_values + self.headline_values):
                return True
        return False

    def check(self, sentence):
        """Returns None if the sentence passes, otherwise the reason it fails."""
        sentence = re.sub(r"[\u2010\u2011\u2012\u2212]", "-", unicodedata.normalize("NFKC", sentence))
        whole_period = _period(sentence)
        clauses = [c for c in re.split(CLAUSE_SPLIT, sentence, flags=re.I) if c and c.strip()]
        # numbers: judged against the indicators named in their own clause, else in the whole sentence
        sent_keys, sent_sarb = _named(sentence)
        for c in clauses:
            keys, sarb_keys = _named(c)
            for x, is_pct, dec in _nums(c):
                if not self.check_number(x, is_pct, dec, keys or sent_keys, sarb_keys or sent_sarb):
                    return f"number {x:g} does not match the data for {', '.join(k for k, _ in (keys or sent_keys)) or 'any SARB figure or headline'}"
        # directions: the direction word nearest each indicator name; a clause with no indicator
        # (", up 0.3% on the day") inherits the indicator named just before it
        subject = []                                   # first indicator named in the sentence
        for c in clauses:
            keys, _ = _named(c)
            if keys:
                d = _nearest_direction(c)
                subject = subject or keys
            elif subject and _nums(c):                     # ", up 0.3% on the day" refers back to the subject;
                keys, d = subject, _direction(c)           # ", lowering costs" (no figure) does not
            else:
                continue
            if d == 0:
                continue
            per = _period(c) or whole_period or "1D"
            votes = []
            for k, sign in keys:
                r = self.ind.get(k)
                ch = r and r["chg"].get(per)
                if ch is None or abs(ch) < (0.0005 if r["kind"] != "yield" else 0.005):
                    continue                               # flat or unknown: nothing to contradict
                votes.append((k, (1 if ch > 0 else -1) * sign == d))
            if votes and sum(ok for _, ok in votes) * 2 < len(votes) + (1 if len(votes) > 1 else 0):
                if re.search(ATTRIBUTION, sentence, re.I) and all(self._headline_says(k, d * sign) for k, sign in keys):
                    continue                               # an attributed news report that a headline backs up
                return "; ".join(self._why(k, sign, d, per) for (k, ok), (_, sign) in zip(votes, keys) if not ok)
        return None


def fact_check(brief, snap, sarb, headlines):
    """Removes lines that fail. Returns a report: list of {field, text, reason}."""
    chk = Checker(snap, sarb, headlines)
    report = []
    for key in ("what_moved", "so_what", "watch"):
        keep = []
        for b in brief.get(key, []):
            b = unicodedata.normalize("NFKC", str(b))      # odd spaces (e.g. U+202F) -> plain
            b = re.sub(r"\s*\((?:see )?headlines? [\d, ]+\)|\s*\[\d+\]", "", b)
            why = chk.check(b)
            if why:
                report.append({"field": key, "text": b, "reason": why})
            else:
                keep.append(b)
        brief[key] = keep
    head = unicodedata.normalize("NFKC", brief.get("headline", ""))
    why = chk.check(head) if head else "empty"
    if why:
        report.append({"field": "headline", "text": head, "reason": why})
        brief["headline"] = brief["what_moved"][0] if brief.get("what_moved") else "Markets data updated"
    return report
