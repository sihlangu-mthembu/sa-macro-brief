-- depends: gold_returns_daily
-- Performance by period and ex-post risk (daily data, 252 trading days a year).
CREATE OR REPLACE TABLE gold_index_daily AS
SELECT price_date, port_ret, bench_ret, active_ret,
  EXP(SUM(LN(1 + port_ret)) OVER (ORDER BY price_date ROWS UNBOUNDED PRECEDING)) AS port_index,
  EXP(SUM(LN(1 + bench_ret)) OVER (ORDER BY price_date ROWS UNBOUNDED PRECEDING)) AS bench_index,
  ROW_NUMBER() OVER (ORDER BY price_date DESC) AS days_back
FROM gold_returns_daily;

CREATE OR REPLACE TABLE gold_drawdown_daily AS
SELECT price_date, port_index, bench_index,
  port_index / MAX(port_index) OVER (ORDER BY price_date ROWS UNBOUNDED PRECEDING) - 1 AS port_drawdown,
  bench_index / MAX(bench_index) OVER (ORDER BY price_date ROWS UNBOUNDED PRECEDING) - 1 AS bench_drawdown
FROM gold_index_daily;

CREATE OR REPLACE TABLE gold_performance AS
WITH lastd AS (SELECT MAX(price_date) AS d FROM gold_returns_daily),
periods AS (
  SELECT 'MTD' AS period, 1 AS ord, CAST(date_trunc('month', d) AS DATE) AS start_date FROM lastd
  UNION ALL SELECT 'QTD', 2, CAST(date_trunc('quarter', d) AS DATE) FROM lastd
  UNION ALL SELECT 'YTD', 3, CAST(date_trunc('year', d) AS DATE) FROM lastd
  UNION ALL SELECT '1 year', 4, (SELECT MIN(price_date) FROM gold_index_daily WHERE days_back <= 252) FROM lastd
  UNION ALL SELECT 'Since inception', 5, (SELECT MIN(price_date) FROM gold_returns_daily) FROM lastd
)
SELECT p.period, p.ord, p.start_date, MAX(r.price_date) AS end_date, COUNT(*) AS days,
  EXP(SUM(LN(1 + r.port_ret))) - 1 AS port_ret,
  EXP(SUM(LN(1 + r.bench_ret))) - 1 AS bench_ret,
  (EXP(SUM(LN(1 + r.port_ret))) - 1) - (EXP(SUM(LN(1 + r.bench_ret))) - 1) AS active_ret
FROM periods p JOIN gold_returns_daily r ON r.price_date >= p.start_date
GROUP BY p.period, p.ord, p.start_date;

CREATE OR REPLACE TABLE gold_risk AS
WITH bounds AS (
  SELECT '1 year' AS window_name, (SELECT MIN(price_date) FROM gold_index_daily WHERE days_back <= 252) AS start_date
  -- the first day has no return (it is the starting price), so it is left out of the risk statistics
  UNION ALL SELECT 'Since inception', (SELECT MIN(price_date) FROM gold_returns_daily
                                       WHERE price_date > (SELECT MIN(price_date) FROM gold_returns_daily))
),
r AS (SELECT b.window_name, d.* FROM bounds b JOIN gold_returns_daily d ON d.price_date >= b.start_date),
idx AS (
  SELECT window_name, price_date,
    EXP(SUM(LN(1 + port_ret)) OVER (PARTITION BY window_name ORDER BY price_date ROWS UNBOUNDED PRECEDING)) AS port_index
  FROM r
),
dd AS (
  SELECT window_name, MIN(port_index / run_max - 1) AS max_drawdown
  FROM (SELECT idx.*, MAX(port_index) OVER (PARTITION BY window_name ORDER BY price_date ROWS UNBOUNDED PRECEDING) AS run_max
        FROM idx) x
  GROUP BY window_name
)
SELECT r.window_name, COUNT(*) AS days,
  STDDEV_SAMP(port_ret) * SQRT(252) AS port_vol,
  STDDEV_SAMP(bench_ret) * SQRT(252) AS bench_vol,
  STDDEV_SAMP(active_ret) * SQRT(252) AS tracking_error,
  AVG(active_ret) * 252 / NULLIF(STDDEV_SAMP(active_ret) * SQRT(252), 0) AS information_ratio,
  COVAR_SAMP(port_ret, bench_ret) / NULLIF(VAR_SAMP(bench_ret), 0) AS beta,
  PERCENTILE_CONT(0.05) WITHIN GROUP (ORDER BY port_ret) AS var95_1day,
  MAX(dd.max_drawdown) AS max_drawdown
FROM r JOIN dd ON dd.window_name = r.window_name
GROUP BY r.window_name;
