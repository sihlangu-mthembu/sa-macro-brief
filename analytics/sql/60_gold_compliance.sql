-- depends: gold_weights_daily, ref_instruments, ref_limits
-- Regulation 28 and mandate limits checked on every day's end-of-day weights.
CREATE OR REPLACE TABLE gold_exposure_daily AS
SELECT w.price_date, l.limit_id, SUM(w.w_eod) AS exposure
FROM gold_weights_daily w
JOIN ref_instruments i ON i.instrument_id = w.instrument_id
JOIN ref_limits l ON (l.dimension = 'offshore' AND i.is_offshore)
                  OR (l.dimension = i.reg28_category) OR (l.dimension = i.asset_class)
WHERE w.side = 'portfolio'
GROUP BY w.price_date, l.limit_id;

CREATE OR REPLACE TABLE gold_compliance_daily AS
SELECT d.price_date, l.limit_id, l.regime, l.rule_name, l.kind, l.limit_value, COALESCE(e.exposure, 0) AS exposure,
  CASE
    WHEN l.kind = 'max' AND COALESCE(e.exposure, 0) > l.limit_value THEN 'BREACH'
    WHEN l.kind = 'max' AND COALESCE(e.exposure, 0) > l.limit_value - l.warn_buffer THEN 'WARN'
    WHEN l.kind = 'min' AND COALESCE(e.exposure, 0) < l.limit_value THEN 'BREACH'
    WHEN l.kind = 'min' AND COALESCE(e.exposure, 0) < l.limit_value + l.warn_buffer THEN 'WARN'
    ELSE 'PASS' END AS status
FROM (SELECT DISTINCT price_date FROM gold_weights_daily) d
CROSS JOIN ref_limits l
LEFT JOIN gold_exposure_daily e ON e.price_date = d.price_date AND e.limit_id = l.limit_id;
