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

# Target weights, rebalanced at each month start; buy-and-hold inside the month (weights drift).
PORTFOLIO = {"STXIND": 0.16, "STXFIN": 0.10, "STXRES": 0.14, "CSPROP": 0.05, "STXGOV": 0.15, "STXILB": 0.05,
             "STX500": 0.27, "GLD": 0.03, "CASH": 0.05}
BENCHMARK = {"STX40": 0.45, "STXPRO": 0.05, "STXGOV": 0.22, "STXWDM": 0.23, "CASH": 0.05}

# Cash accrues daily at this annual rate (actual/365). Assumption, stated in the report: the SARB repo rate.
CASH_RATE = 0.0675

# Regulation 28 of the Pension Funds Act (maximum % of fund) and the fund's own mandate limits.
# kind: "max" or "min"; warn_buffer: how close to the limit triggers WARN.
LIMITS = [
    ("REG28", "Offshore assets", "offshore", "max", 0.45, 0.02),
    ("REG28", "Equities (SA + offshore)", "Equity", "max", 0.75, 0.02),
    ("REG28", "Property", "Property", "max", 0.25, 0.02),
    ("REG28", "Commodities", "Commodities", "max", 0.10, 0.01),
    ("MANDATE", "Offshore assets (fund mandate)", "offshore", "max", 0.28, 0.005),
    ("MANDATE", "SA equity (fund mandate)", "SA equity", "min", 0.35, 0.01),
    ("MANDATE", "Cash (fund mandate)", "Cash", "min", 0.02, 0.005),
]
