-- depends: silver_prices
-- Daily total return per instrument (0 on the first valuation day).
CREATE OR REPLACE TABLE silver_returns AS
SELECT price_date, instrument_id, close,
  COALESCE(close / LAG(close) OVER (PARTITION BY instrument_id ORDER BY price_date) - 1, 0) AS ret,
  CAST(date_trunc('month', price_date) AS DATE) AS month_start
FROM silver_prices
WHERE close IS NOT NULL;
