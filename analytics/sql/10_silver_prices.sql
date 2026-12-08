-- depends: bronze_prices, ref_instruments
-- Silver prices: one clean price per instrument per JSE trading day.
--  * calendar = days the Satrix 40 traded (the JSE calendar)
--  * bad ticks (a jump of more than 25% that reverses within 3 days) are removed and flagged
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
    LAG(raw_close, 1) OVER w AS p1, LAG(raw_close, 2) OVER w AS p2, LAG(raw_close, 3) OVER w AS p3,
    LEAD(raw_close, 1) OVER w AS n1, LEAD(raw_close, 2) OVER w AS n2, LEAD(raw_close, 3) OVER w AS n3
  FROM raw
  WINDOW w AS (PARTITION BY instrument_id ORDER BY price_date)
),
-- A bad tick is a price more than 25% away from the level before it, where the price returns to that level
-- (within 10%) within 3 days. That catches one-, two- and three-day errors, not just one-day spikes.
-- Genuine moves that persist are kept (and flagged later as extreme moves).
flagged AS (
  SELECT price_date, instrument_id, raw_close,
    CASE WHEN raw_close IS NULL OR raw_close <= 0 THEN FALSE
         WHEN EXISTS_BAD = 1 THEN TRUE ELSE FALSE END AS is_bad_tick
  FROM (
    SELECT *, CASE WHEN
      (p1 > 0 AND (raw_close / p1 > 1.25 OR raw_close / p1 < 0.8) AND (
         (n1 > 0 AND n1 / p1 BETWEEN 0.9 AND 1.1) OR (n2 > 0 AND n2 / p1 BETWEEN 0.9 AND 1.1) OR (n3 > 0 AND n3 / p1 BETWEEN 0.9 AND 1.1)))
      OR (p2 > 0 AND (raw_close / p2 > 1.25 OR raw_close / p2 < 0.8) AND (
         (n1 > 0 AND n1 / p2 BETWEEN 0.9 AND 1.1) OR (n2 > 0 AND n2 / p2 BETWEEN 0.9 AND 1.1)))
      OR (p3 > 0 AND (raw_close / p3 > 1.25 OR raw_close / p3 < 0.8) AND n1 > 0 AND n1 / p3 BETWEEN 0.9 AND 1.1)
      THEN 1 ELSE 0 END AS EXISTS_BAD
    FROM ticks
  ) t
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
