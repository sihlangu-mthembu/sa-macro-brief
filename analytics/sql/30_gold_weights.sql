-- depends: silver_returns, ref_weights
-- Holdings weights per day for the portfolio and the benchmark. Both rebalance to target at each month
-- start and are buy-and-hold inside the month, so weights drift with prices (as real funds do).
-- bod = start-of-day weight (used for returns), eod = end-of-day weight (used for compliance).
CREATE OR REPLACE TABLE gold_weights_daily AS
WITH g AS (
  SELECT w.side, r.price_date, r.month_start, r.instrument_id, w.target_weight, r.ret,
    EXP(SUM(LN(1 + r.ret)) OVER (PARTITION BY w.side, r.instrument_id, r.month_start
                                 ORDER BY r.price_date ROWS UNBOUNDED PRECEDING)) AS growth
  FROM silver_returns r JOIN ref_weights w ON w.instrument_id = r.instrument_id
),
v AS (
  SELECT *, target_weight * growth / (1 + ret) AS v_bod, target_weight * growth AS v_eod FROM g
)
SELECT side, price_date, month_start, instrument_id, target_weight, ret,
  v_bod / SUM(v_bod) OVER (PARTITION BY side, price_date) AS w_bod,
  v_eod / SUM(v_eod) OVER (PARTITION BY side, price_date) AS w_eod
FROM v;

CREATE OR REPLACE TABLE gold_returns_daily AS
SELECT price_date,
  SUM(CASE WHEN side = 'portfolio' THEN w_bod * ret ELSE 0 END) AS port_ret,
  SUM(CASE WHEN side = 'benchmark' THEN w_bod * ret ELSE 0 END) AS bench_ret,
  SUM(CASE WHEN side = 'portfolio' THEN w_bod * ret ELSE -w_bod * ret END) AS active_ret
FROM gold_weights_daily
GROUP BY price_date;
