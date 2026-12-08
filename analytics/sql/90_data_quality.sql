-- depends: silver_prices, silver_returns, gold_weights_daily, gold_returns_daily, gold_returns_monthly, gold_attribution_monthly, gold_sleeve_monthly
-- Data-quality and control checks. Each row: check, status (PASS/WARN/FAIL), measured value, detail.
CREATE OR REPLACE TABLE dq_results AS
SELECT 'Missing prices filled with last good price' AS check_name,
  CASE WHEN SUM(CASE WHEN is_filled THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'WARN' END AS status,
  CAST(SUM(CASE WHEN is_filled THEN 1 ELSE 0 END) AS DOUBLE) AS measured, 'instrument-days without a usable price' AS detail
FROM silver_prices WHERE instrument_id <> 'CASH'
UNION ALL
SELECT 'Bad ticks removed', CASE WHEN SUM(CASE WHEN is_bad_tick THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'WARN' END,
  CAST(SUM(CASE WHEN is_bad_tick THEN 1 ELSE 0 END) AS DOUBLE), 'one-day jumps over 25% that reversed next day'
FROM silver_prices
UNION ALL
SELECT 'Stale prices (more than 3 days unchanged by a fill)',
  CASE WHEN MAX(stale_days) <= 3 THEN 'PASS' ELSE 'FAIL' END, CAST(MAX(stale_days) AS DOUBLE), 'longest fill in trading days'
FROM silver_prices
UNION ALL
SELECT 'Latest price for every holding', CASE WHEN SUM(CASE WHEN is_filled THEN 1 ELSE 0 END) = 0 THEN 'PASS' ELSE 'FAIL' END,
  CAST(SUM(CASE WHEN is_filled THEN 1 ELSE 0 END) AS DOUBLE), 'holdings priced from an earlier day on the valuation date'
FROM silver_prices WHERE price_date = (SELECT MAX(price_date) FROM silver_prices) AND instrument_id <> 'CASH'
UNION ALL
SELECT 'Weights sum to 100% every day', CASE WHEN MAX(ABS(s - 1)) < 1e-9 THEN 'PASS' ELSE 'FAIL' END, MAX(ABS(s - 1)),
  'largest gap from 100% across portfolio and benchmark, start and end of day'
FROM (SELECT side, price_date, SUM(w_bod) AS s FROM gold_weights_daily GROUP BY side, price_date
      UNION ALL SELECT side, price_date, SUM(w_eod) FROM gold_weights_daily GROUP BY side, price_date) t1
UNION ALL
SELECT 'Daily returns reconcile to monthly holdings x weights', CASE WHEN MAX(ABS(m.port_ret - a.rp_total)) < 1e-8
  AND MAX(ABS(m.bench_ret - a.rb_total)) < 1e-8 THEN 'PASS' ELSE 'FAIL' END,
  GREATEST(MAX(ABS(m.port_ret - a.rp_total)), MAX(ABS(m.bench_ret - a.rb_total))),
  'compounded daily fund return vs sum of month-start weight x holding return'
FROM gold_returns_monthly m JOIN (SELECT DISTINCT month_start, rp_total, rb_total FROM gold_attribution_monthly) a
  ON a.month_start = m.month_start
UNION ALL
SELECT 'Attribution effects add up to active return', CASE WHEN MAX(ABS(d)) < 1e-12 THEN 'PASS' ELSE 'FAIL' END, MAX(ABS(d)),
  'allocation + selection + interaction vs fund minus benchmark, each month'
-- recomputed from the three effects, not the stored total, so a wrong component can't hide behind a right total
FROM (SELECT month_start, SUM(allocation + selection + interaction) - (MAX(rp_total) - MAX(rb_total)) AS d
      FROM gold_attribution_monthly GROUP BY month_start) t2
UNION ALL
SELECT 'Extreme daily moves after cleaning', CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END, CAST(COUNT(*) AS DOUBLE),
  'instrument-days with a move over 15% (check against news before reporting)'
FROM silver_returns WHERE ABS(ret) > 0.15;

-- Exception list for analysts: every price that was removed or filled, so it can be checked at source.
CREATE OR REPLACE TABLE dq_exceptions AS
SELECT price_date, instrument_id,
  CASE WHEN is_bad_tick THEN 'Bad tick removed' ELSE 'Missing price filled' END AS issue,
  raw_close, close AS used_close, stale_days
FROM silver_prices
WHERE (is_bad_tick OR is_filled) AND instrument_id <> 'CASH';
