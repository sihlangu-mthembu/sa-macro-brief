-- depends: silver_returns, ref_weights, ref_instruments, gold_returns_daily
-- Monthly returns by asset class and Brinson-Fachler attribution (arithmetic, single period).
-- With month-start rebalancing, month-start weights x monthly holding returns reproduce the fund's
-- compounded daily return exactly; the data-quality step checks that reconciliation.
CREATE OR REPLACE TABLE gold_holding_monthly AS
SELECT month_start, instrument_id, EXP(SUM(LN(1 + ret))) - 1 AS ret, MAX(price_date) AS last_date
FROM silver_returns GROUP BY month_start, instrument_id;

CREATE OR REPLACE TABLE gold_sleeve_monthly AS
SELECT h.month_start, w.side, i.asset_class,
  SUM(w.target_weight) AS weight,
  SUM(w.target_weight * h.ret) / SUM(w.target_weight) AS ret
FROM gold_holding_monthly h
JOIN ref_weights w ON w.instrument_id = h.instrument_id
JOIN ref_instruments i ON i.instrument_id = h.instrument_id
GROUP BY h.month_start, w.side, i.asset_class;

CREATE OR REPLACE TABLE gold_attribution_monthly AS
WITH classes AS (SELECT DISTINCT month_start, asset_class FROM gold_sleeve_monthly),
p AS (SELECT * FROM gold_sleeve_monthly WHERE side = 'portfolio'),
b AS (SELECT * FROM gold_sleeve_monthly WHERE side = 'benchmark'),
j AS (
  SELECT c.month_start, c.asset_class,
    COALESCE(p.weight, 0) AS wp, COALESCE(b.weight, 0) AS wb,
    COALESCE(p.ret, b.ret) AS rp,
    COALESCE(b.ret, p.ret) AS rb   -- a class the benchmark doesn't hold is measured at the fund's own return
  FROM classes c
  LEFT JOIN p ON p.month_start = c.month_start AND p.asset_class = c.asset_class
  LEFT JOIN b ON b.month_start = c.month_start AND b.asset_class = c.asset_class
),
tot AS (SELECT month_start, SUM(wb * rb) AS rb_total, SUM(wp * rp) AS rp_total FROM j GROUP BY month_start)
SELECT j.month_start, j.asset_class, j.wp, j.wb, j.rp, j.rb, t.rp_total, t.rb_total,
  (j.wp - j.wb) * (j.rb - t.rb_total) AS allocation,
  j.wb * (j.rp - j.rb) AS selection,
  (j.wp - j.wb) * (j.rp - j.rb) AS interaction,
  (j.wp - j.wb) * (j.rb - t.rb_total) + j.wb * (j.rp - j.rb) + (j.wp - j.wb) * (j.rp - j.rb) AS total_effect
FROM j JOIN tot t ON t.month_start = j.month_start;

CREATE OR REPLACE TABLE gold_returns_monthly AS
SELECT CAST(date_trunc('month', price_date) AS DATE) AS month_start, MAX(price_date) AS last_date,
  EXP(SUM(LN(1 + port_ret))) - 1 AS port_ret, EXP(SUM(LN(1 + bench_ret))) - 1 AS bench_ret
FROM gold_returns_daily GROUP BY CAST(date_trunc('month', price_date) AS DATE);
