-- depends: bronze_prices, ref_instruments
-- Silver prices: one clean price per instrument per JSE trading day.
--  * calendar = days the Satrix 40 traded (the JSE calendar)
--  * bad ticks (a jump of more than 25% that reverses the next day) are removed and flagged
--  * gaps are filled with the last good price and the number of stale days is recorded
CREATE OR REPLACE TABLE silver_calendar AS
SELECT DISTINCT price_date FROM bronze_prices WHERE instrument_id = 'STX40' AND price_date >= DATE '{inception}';

CREATE OR REPLACE TABLE silver_prices AS
WITH grid AS (
  SELECT c.price_date, i.instrument_id
  FROM silver_calendar c CROSS JOIN ref_instruments i
),
raw AS (
  SELECT g.price_date, g.instrument_id, b.close AS raw_close
  FROM grid g LEFT JOIN (
    SELECT price_date, instrument_id, MAX(close) AS close FROM bronze_prices GROUP BY price_date, instrument_id
  ) b ON b.price_date = g.price_date AND b.instrument_id = g.instrument_id
),
ticks AS (
  SELECT *,
    raw_close / LAG(raw_close) OVER (PARTITION BY instrument_id ORDER BY price_date) AS up,
    LEAD(raw_close) OVER (PARTITION BY instrument_id ORDER BY price_date) / raw_close AS down
  FROM raw
),
flagged AS (
  SELECT price_date, instrument_id, raw_close,
    CASE WHEN raw_close IS NULL OR raw_close <= 0 THEN FALSE
         WHEN (up > 1.25 AND down < 0.8) OR (up < 0.8 AND down > 1.25) THEN TRUE ELSE FALSE END AS is_bad_tick
  FROM ticks
),
good AS (
  SELECT *, CASE WHEN is_bad_tick OR raw_close <= 0 THEN NULL ELSE raw_close END AS good_close
  FROM flagged
),
grouped AS (
  SELECT *, COUNT(good_close) OVER (PARTITION BY instrument_id ORDER BY price_date ROWS UNBOUNDED PRECEDING) AS grp
  FROM good
)
SELECT price_date, instrument_id, raw_close, is_bad_tick,
  MAX(good_close) OVER (PARTITION BY instrument_id, grp) AS close,
  CASE WHEN good_close IS NULL THEN TRUE ELSE FALSE END AS is_filled,
  ROW_NUMBER() OVER (PARTITION BY instrument_id, grp ORDER BY price_date) - 1 AS stale_days
FROM grouped;
