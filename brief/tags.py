"""Tags: the model writes the words, code writes every number.

Before, the model typed numbers and direction words itself, and a fact-check
removed the lines it got wrong (21 lines removed over 26 AI runs from
20 Nov to 17 Dec 2026, mostly the rand's direction). Now the model writes

    "Brent fell {{brent.1d}} on the day, while the rand strengthened {{rand.1m}} this month."

and code checks each line before filling the numbers in:

1. every tag exists in today's facts;
2. no number is typed outside a tag (names like Top 40 or S&P 500 aside);
3. each change tag sits next to its own indicator (no gold move in an oil sentence);
4. the period words match the tag's period ("this month" with a .1m tag);
5. each change tag has its own direction word, it matches the data, and the
   rand is written with rand.* tags, so "stronger" and "weaker" are never inverted;
6. claims without a figure are checked too: "gold rose this month" or "higher metal
   prices" must agree with the data for the period said (all three metals, for
   "metals"), and a direction claim with neither a tag nor a period is refused,
   because it can't be checked. Reported news ("according to reports") is left alone.

A line that fails goes back to the model once with the reasons; if it still
fails it is dropped and recorded. Canaries plant known errors in a passing
line on every run to prove these checks still catch them.

This is the brief's version of the general approach in the evalgate library.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

from .analyse import fmt_value
from .factcheck import ATTRIBUTION, GROUPS, NAMED_NUMBERS, NAMES, PERIODS as PERIOD_PATTERNS, SARB as SARB_NAMES

TAG = re.compile(r"\{\{\s*([a-z0-9_]+)\.([a-z0-9_]+)\s*\}\}")
PERIOD_KEYS = {"1d": "1D", "1w": "1W", "1m": "1M", "ytd": "YTD", "1y": "1Y"}
PERIOD_WORDS = {"1D": "on the day", "1W": "this week", "1M": "this month", "YTD": "year to date", "1Y": "over the year"}

UP = r"ris(?:e|es|ing)|rose|gain(?:s|ed|ing)?|\bup\b|higher|rall(?:y|ies|ied)|rebound(?:s|ed|ing)?|climb(?:s|ed|ing)?|jump(?:s|ed)?|surg(?:e|es|ed|ing)|advanc(?:e|es|ed)|recover(?:s|ed)?|soar(?:s|ed)?|increas(?:e|es|ed)|firm(?:s|ed|er)?|strengthen(?:s|ed|ing)?|stronger|appreciat(?:e|es|ed)"
DOWN = r"fall(?:s|ing)?|fell|drop(?:s|ped)?|slip(?:s|ped)?|\bdown\b|lower|declin(?:e|es|ed|ing)|slid(?:e|es)?|eas(?:e|es|ed|ing)|dip(?:s|ped)?|plung(?:e|es|ed)|tumbl(?:e|es|ed)|retreat(?:s|ed)?|los(?:e|es|t)|slump(?:s|ed)?|decreas(?:e|es|ed)|soft(?:en|ens|ened|er)|weak(?:en|ens|ened|er)|depreciat(?:e|es|ed)"
RAND = re.compile(r"\brand\b", re.I)
DIGIT = re.compile(r"\d")


@dataclass(frozen=True)
class Fact:
    text: str          # what the reader sees, e.g. "1.6%" or "$92.59/bbl"
    direction: int     # +1 up, -1 down, 0 flat or not a change
    period: str | None
    indicator: str


def build_facts(snap: list[dict], sarb: list[dict]) -> dict[str, Fact]:
    """Every number the brief may quote, keyed by tag name ("brent.1d", "rand.1m", "sarb.policy")."""
    facts: dict[str, Fact] = {}
    for r in snap:
        facts[f"{r['key']}.level"] = Fact(fmt_value(r["value"], r["unit"]), 0, None, r["key"])
        for p, key in PERIOD_KEYS.items():
            c = r["chg"].get(key)
            if c is None:
                continue
            if r["kind"] == "yield":
                text, flat = f"{abs(c):.2f} pp", abs(c) < 0.005
            else:
                text, flat = f"{abs(c) * 100:.1f}%", abs(c) < 0.0005
            d = 0 if flat else (1 if c > 0 else -1)
            facts[f"{r['key']}.{p}"] = Fact(text, d, key, r["key"])
            if r["key"] == "usdzar":   # the rand is the mirror of USD/ZAR: give it its own tags
                facts[f"rand.{p}"] = Fact(text, -d, key, "rand")
    for x in sarb:
        n = x["name"].lower()
        for rx, short in SARB_NAMES.items():
            if re.search(rx, n) and f"sarb.{short}" not in facts:
                facts[f"sarb.{short}"] = Fact(f"{x['value']:g}%", 0, None, "sarb")
    return facts


def facts_for_prompt(facts: dict[str, Fact]) -> str:
    lines = []
    for name, f in facts.items():
        if f.period:
            way = {1: "up", -1: "down", 0: "flat"}[f.direction]
            if f.indicator == "rand":
                way = {1: "rand STRONGER", -1: "rand WEAKER", 0: "rand flat"}[f.direction]
            lines.append(f"{{{{{name}}}}} = {f.text}, {way}, {PERIOD_WORDS[f.period]}")
        else:
            lines.append(f"{{{{{name}}}}} = {f.text}")
    return "\n".join(lines)


def _clauses(line: str) -> list[str]:
    return [c for c in re.split(r"[;:,]|\bwhile\b|\bbut\b|\bwhereas\b|\band\b|–|—", line) if c.strip()]


def _period_in(text: str) -> str | None:
    t = TAG.sub(" ", text).lower()        # a tag's own name ("gold.1d") is not the writer saying "1d"
    for rx, key in PERIOD_PATTERNS:
        if re.search(rx, t):
            return key
    return None


def _names(text: str) -> set[str]:
    text = TAG.sub(" ", text)              # "{{brent.1d}}" must not count as naming Brent
    t = text.lower()
    found = {k for k, pats in NAMES.items() for rx, _ in pats if re.search(rx, t)}
    if RAND.search(text):
        found.add("rand")
    if re.search(r"\bsarb\b|repo|prime|policy rate|inflation|\bcpi\b|\bppi\b", t):
        found.add("sarb")
    return found


def _direction_near(clause: str, tag_pos: int) -> int:
    """Direction of the direction word nearest the tag within its clause (0 if none)."""
    best = None
    for m in re.finditer(rf"\b(?:{UP})\b|\b(?:{DOWN})\b", clause, re.I):
        d = 1 if re.fullmatch(rf"(?:{UP})", m.group(0), re.I) else -1
        dist = abs(m.start() - tag_pos)
        if best is None or dist < best[0]:
            best = (dist, d)
    return best[1] if best else 0


def check_line(line: str, facts: dict[str, Fact]) -> list[str]:
    """Reasons the tagged line fails; empty means it passes."""
    problems: list[str] = []
    tags = [(m.group(1) + "." + m.group(2), m) for m in TAG.finditer(line)]
    for name, _ in tags:
        if name not in facts:
            problems.append(f"unknown tag {{{{{name}}}}}")
    bare = re.sub(NAMED_NUMBERS, " ", TAG.sub(" ", line), flags=re.I)
    bare = re.sub(r"\b(?:19|20)\d{2}\b", " ", bare)            # years
    if DIGIT.search(bare):
        problems.append("a number was typed instead of using a tag")
    whole_period = _period_in(line)
    for clause in _clauses(line):
        for m in TAG.finditer(clause):
            name = m.group(1) + "." + m.group(2)
            f = facts.get(name)
            if not f:
                continue
            here = _names(clause) or _names(line)
            if f.indicator not in here:
                problems.append(f"{{{{{name}}}}} is not next to its indicator")
            if f.indicator == "usdzar" and f.period and RAND.search(line) and not re.search(r"usd/zar", line, re.I):
                problems.append(f"{{{{{name}}}}}: write about the rand with rand.* tags")
            if f.period:
                said = _period_in(clause) or whole_period
                if said is None:
                    problems.append(f"{{{{{name}}}}}: the sentence must say the period ({PERIOD_WORDS[f.period]})")
                elif said != f.period:
                    problems.append(f"{{{{{name}}}}} is {PERIOD_WORDS[f.period]}, but the sentence says "
                                    f"{PERIOD_WORDS[said]}")
                d = _direction_near(clause, m.start())
                if f.direction and not d:
                    problems.append(f"{{{{{name}}}}} needs its own direction word (e.g. "
                                    f"{'strengthened/weakened' if f.indicator == 'rand' else 'rose/fell'}): "
                                    "a figure without a direction can't be read")
                if d and f.direction and d != f.direction:
                    problems.append(f"{{{{{name}}}}} moved {'up' if f.direction > 0 else 'down'}"
                                    f"{' (rand stronger)' if f.indicator == 'rand' and f.direction > 0 else ''}"
                                    f"{' (rand weaker)' if f.indicator == 'rand' and f.direction < 0 else ''}, "
                                    "but the sentence says the opposite")
    problems += check_claims(line, facts)
    return problems


KEY_OF = {v: k for k, v in PERIOD_KEYS.items()}          # "1M" -> "1m"
SAY = {"gold": "Gold", "platinum": "Platinum", "copper": "Copper", "brent": "Brent crude", "top40": "The JSE Top 40",
       "sp500": "The S&P 500", "em": "Emerging-market stocks", "us10y": "The US 10-year yield"}


WORD = re.compile(r"[A-Za-z&/$]+(?:'s)?")
NEAR = 3              # a direction word belongs to a name at most this many words away


def _mentions(clause: str) -> list[tuple[int, str, int, str]]:
    """(word index, indicator, sign, words used) for every indicator named; sign -1 for the rand."""
    clause = re.sub(r"(\d)\s*r/\$", r"\1", clause, flags=re.I)
    words = [(m.start(), m.group(0)) for m in WORD.finditer(clause)]
    idx = lambda pos: max(i for i, (st, _) in enumerate(words) if st <= pos) if words else 0  # noqa: E731
    out = []
    t = clause.lower()
    for key, pats in NAMES.items():
        for rx, sign in pats:
            for m in re.finditer(rx, t):
                out.append((idx(m.start()), key, sign, m.group(0)))
    for rx, members in GROUPS.items():
        for m in re.finditer(rx, t):
            out += [(idx(m.start()), k, 1, m.group(0)) for k in members]
    return out


def _claims(clause: str) -> list[tuple[str, int, int, str]]:
    """(indicator, sign, direction, words) for each name with a direction word next to it.
    Each name takes its nearest direction word; a tie between opposite words is ambiguous and skipped."""
    clause = re.sub(r"(\d)\s*r/\$", r"\1", clause, flags=re.I)       # "17.39 R/$" is a unit, not a subject
    words = [(m.start(), m.group(0)) for m in WORD.finditer(clause)]
    dirs = []
    for i, (_, w) in enumerate(words):
        if re.fullmatch(rf"(?:{UP})", w, re.I):
            dirs.append((i, 1))
        elif re.fullmatch(rf"(?:{DOWN})", w, re.I):
            dirs.append((i, -1))
    out = []
    for at, key, sign, said in _mentions(clause):
        near = [(abs(i - at), d) for i, d in dirs if abs(i - at) <= NEAR]
        if not near:
            continue
        best = min(x for x, _ in near)
        ds = {d for x, d in near if x == best}
        if len(ds) == 1:
            out.append((key, sign, ds.pop(), said))
    return out


def check_claims(line: str, facts: dict[str, Fact]) -> list[str]:
    """Direction claims written without a tag: 'gold rose this month', 'higher metal prices'.

    With a period ("this month"), the claim must match that period's move. With none, it must match
    the day's or the month's move: a claim that contradicts both is wrong on any reading."""
    problems: list[str] = []
    if re.search(ATTRIBUTION, line, re.I):          # reported news, not the brief's own claim
        return problems
    line = re.sub(r"[\u2010-\u2015]", "-", line)    # typographic hyphens, as in "month‐on‐month"
    whole_period = _period_in(line)
    for clause in _clauses(line):
        if TAG.search(clause):
            continue
        clause = re.sub(r"\b(?:jse|gold|platinum|pgm|copper|oil|metals?)\s+(?:producers|miners|mining|shares|stocks|"
                        r"counters|companies|names)\b", "companies", clause, flags=re.I)   # companies: no data to check
        clause = re.sub(r"\bagainst the (?:us )?dollar\b|\b(?:us )?dollar[-\s](?:priced|denominated|based|costs?|"
                        r"earnings|revenues?)\b", "abroad", clause, flags=re.I)   # the dollar as a yardstick, not a subject
        period = _period_in(clause) or whole_period
        seen, found = set(), {}
        for key, sign, d, said in _claims(clause):
            if (key, sign * d) in seen:
                continue
            seen.add((key, sign * d))
            rand = sign < 0
            way = ("strengthened" if d > 0 else "weakened") if rand else ("went up" if d > 0 else "went down")
            periods = [period] if period else ["1D", "1M"]
            got = [(p, facts.get(f"{key}.{KEY_OF[p]}")) for p in periods]
            got = [(p, f) for p, f in got if f and f.direction]
            if not got or any(f.direction == d * sign for _, f in got):
                continue
            actual = "; ".join(
                (f"the rand {'weakened' if f.direction > 0 else 'strengthened'} {f.text}" if rand else
                 f"{key} {'rose' if f.direction > 0 else 'fell'} {f.text}") + f" {PERIOD_WORDS[p]}" for p, f in got)
            when = PERIOD_WORDS[period] if period else "(no period given: checked against the day and the month)"
            found.setdefault((said, way, when), []).append(actual)
        for (said, way, when), actual in found.items():
            problems.append(f"'{clause.strip()}' says {said} {way} {when}, but " + "; ".join(actual))
    return problems


def fill(line: str, facts: dict[str, Fact]) -> str:
    return TAG.sub(lambda m: facts[m.group(1) + "." + m.group(2)].text, line)


SWAP = {"rose": "fell", "fell": "rose", "up": "down", "down": "up", "gained": "lost", "lost": "gained",
        "higher": "lower", "lower": "higher", "strengthened": "weakened", "weakened": "strengthened",
        "firmed": "softened", "softened": "firmed", "climbed": "slipped", "slipped": "climbed",
        "rallied": "dropped", "dropped": "rallied", "stronger": "weaker", "weaker": "stronger",
        "rises": "falls", "falls": "rises", "gains": "loses", "loses": "gains", "rising": "falling", "falling": "rising"}
PERIOD_SWAP = {"on the day": "this month", "this week": "on the day", "this month": "this week",
               "year to date": "over the year", "over the year": "year to date"}


def run_canaries(lines: list[str], facts: dict[str, Fact], seed: int = 0) -> list[dict]:
    """Plant known errors in passing lines; each must be caught. Returns one record per canary."""
    rng = random.Random(seed)
    good = [l for l in lines if TAG.search(l) and not check_line(l, facts)]
    if not good:
        return []
    out = []
    line = rng.choice(good)
    m = rng.choice(list(TAG.finditer(line)))
    name = m.group(1) + "." + m.group(2)
    planted = {
        "typed number": line[:m.start()] + facts[name].text + line[m.end():],
        "unknown tag": line[:m.start()] + "{{" + name + "x}}" + line[m.end():],
    }
    words = [w for w in re.finditer(r"[A-Za-z]+", line) if w.group(0).lower() in SWAP]
    directed = [w for w in words if any(facts.get(t.group(1) + "." + t.group(2)) and
                                        facts[t.group(1) + "." + t.group(2)].direction for t in TAG.finditer(line))]
    if directed:
        w = rng.choice(directed)
        planted["direction swapped"] = line[:w.start()] + SWAP[w.group(0).lower()] + line[w.end():]
    for phrase, other in PERIOD_SWAP.items():
        if phrase in line.lower():
            i = line.lower().index(phrase)
            planted["period swapped"] = line[:i] + other + line[i + len(phrase):]
            break
    moved = [k for k, f in facts.items() if k.endswith(".1m") and f.direction and f.indicator in SAY]
    if moved:
        k = rng.choice(sorted(moved))
        planted["untagged claim"] = f"{SAY[facts[k].indicator]} {'fell' if facts[k].direction > 0 else 'rose'} this month."
    for kind, bad in planted.items():
        out.append({"kind": kind, "caught": bool(check_line(bad, facts))})
    return out
