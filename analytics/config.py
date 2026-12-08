"""The demo fund, its benchmark and its rules. Edit here to model a different mandate.

All instruments are JSE-listed ETFs (total-return prices from Yahoo Finance, dividends reinvested) so the
whole pipeline runs on free, public data. A real deployment would read holdings and benchmark returns from
the administrator's data instead; nothing downstream changes.
"""

FUND_NAME = "Demo Balanced Fund (Reg 28)"
BENCHMARK_NAME = "Composite benchmark"
INCEPTION = "2025-01-02"          # first valuation date
CURRENCY = "ZAR"

# instrument id, name, Yahoo ticker, asset class, Reg 28 category
INSTRUMENTS = [
    ("STXIND", "Satrix Industrials", "STXIND.JO", "SA equity", "Equity"),
    ("STXFIN", "Satrix Financials", "STXFIN.JO", "SA equity", "Equity"),
    ("STXRES", "Satrix Resources", "STXRES.JO", "SA equity", "Equity"),
    ("STX40", "Satrix 40", "STX40.JO", "SA equity", "Equity"),
    ("CSPROP", "CoreShares SA Property", "CSPROP.JO", "SA property", "Property"),
    ("STXPRO", "Satrix Property", "STXPRO.JO", "SA property", "Property"),
    ("STXGOV", "Satrix SA Government Bond", "STXGOV.JO", "SA bonds", "Debt"),
    ("STXILB", "Satrix Inflation-Linked Bond", "STXILB.JO", "SA bonds", "Debt"),
    ("STX500", "Satrix S&P 500 (rand)", "STX500.JO", "Offshore equity", "Equity"),
    ("STXWDM", "Satrix MSCI World (rand)", "STXWDM.JO", "Offshore equity", "Equity"),
    ("GLD", "NewGold (gold)", "GLD.JO", "Commodities", "Commodities"),
    ("CASH", "Cash (accrues at the SARB repo rate)", None, "Cash", "Cash"),
]
OFFSHORE = {"STX500", "STXWDM"}   # for the Reg 28 offshore limit
# Holdings that are collective investment scheme portfolios (CIS ETFs). NewGold is listed like an ETF but is
# issued as debentures, not as a CIS portfolio, so it doesn't count towards the BN 90 fund-of-funds rules.
CIS = {"STXIND", "STXFIN", "STXRES", "STX40", "CSPROP", "STXPRO", "STXGOV", "STXILB", "STX500", "STXWDM"}

# Target weights, rebalanced at each month start; buy-and-hold inside the month (weights drift).
PORTFOLIO = {"STXIND": 0.16, "STXFIN": 0.10, "STXRES": 0.14, "CSPROP": 0.05, "STXGOV": 0.15, "STXILB": 0.05,
             "STX500": 0.27, "GLD": 0.03, "CASH": 0.05}
BENCHMARK = {"STX40": 0.45, "STXPRO": 0.05, "STXGOV": 0.22, "STXWDM": 0.23, "CASH": 0.05}

# Cash accrues daily at this annual rate (actual/365). Assumption, stated in the report: the SARB repo rate.
CASH_RATE = 0.0675

# Regulation 28 of the Pension Funds Act (maximum % of fund) and the fund's own mandate limits.
# kind: "max" or "min"; warn_buffer: how close to the limit triggers WARN; optional unit: "pct" (default) or "count".
LIMITS = [
    ("REG28", "Offshore assets", "offshore", "max", 0.45, 0.02),
    ("REG28", "Equities (SA + offshore)", "Equity", "max", 0.75, 0.02),
    ("REG28", "Property", "Property", "max", 0.25, 0.02),
    ("REG28", "Commodities", "Commodities", "max", 0.10, 0.01),
    ("MANDATE", "Offshore assets (fund mandate)", "offshore", "max", 0.28, 0.005),
    ("MANDATE", "SA equity (fund mandate)", "SA equity", "min", 0.35, 0.01),
    ("MANDATE", "Cash (fund mandate)", "Cash", "min", 0.02, 0.005),
    # Board Notice 90 of 2014 (CISCA), Chapter III: the fund is unitised and holds CIS ETFs, so it is treated as a
    # fund-of-funds portfolio. Para 10(a): at least two other portfolios, none above 75% of market value. A
    # market-driven excess is allowed but no further purchases may be made while it lasts (para 10(b)).
    ("BN90", "Fund of funds: largest single underlying portfolio", "largest_cis", "max", 0.75, 0.05),
    ("BN90", "Fund of funds: number of underlying portfolios", "cis_count", "min", 2, 0, "count"),
]
# Not modelled, and why: BN 52 of 2015 governs hedge funds (this fund isn't one); Reg 28 issuer limits and
# BN 90 per-issuer equity limits need look-through to the ETFs' constituents, which free data doesn't give.

# Attribution linking: the method reported as the headline. Carino, Menchero and GRAP are all computed and
# compared on the Attribution sheet, so a reviewer can see whether the choice of method matters.
LINKING_METHOD = "carino"

# Money in and out of the fund (rand, end of day). Illustrative flows, not a real fund's: monthly member
# contributions, one large transfer in, one large withdrawal. Flows let the report show both kinds of return:
# time-weighted (measures the manager; flows stripped out) and money-weighted (IRR; includes the client's timing).
INITIAL_VALUE = 100_000_000
FLOWS = (
    [(f"{y}-{m:02d}-25", 1_500_000, "Monthly member contributions") for y in (2025, 2026) for m in range(1, 13)]
    + [("2025-04-03", 25_000_000, "Transfer in from another fund"),
       ("2025-11-03", -15_000_000, "Withdrawal: benefit payments"),
       ("2026-06-01", 10_000_000, "Transfer in from another fund")]
)
LARGE_FLOW = 0.05          # flows above this share of fund value are flagged for review
MD_TOLERANCE = 0.001       # Modified Dietz vs daily time-weighted return: flag a month that differs by more
LINKING_TOLERANCE = 0.0005 # flag an asset-class effect whose linked value differs across methods by more
