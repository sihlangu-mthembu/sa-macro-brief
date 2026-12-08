-- depends: gold_weights_daily, ref_instruments, ref_limits
-- Regulation 28, BN 90 fund-of-funds and mandate limits checked on every day's end-of-day weights.
CREATE OR REPLACE TABLE gold_exposure_daily AS
SELECT w.price_date, l.limit_id, SUM(w.w_eod) AS exposure
FROM gold_weights_daily w
JOIN ref_instruments i ON i.instrument_id = w.instrument_id
JOIN ref_limits l ON (l.dimension = 'offshore' AND i.is_offshore)
                  OR (l.dimension = i.reg28_category) OR (l.dimension = i.asset_class)
WHERE w.side = 'portfolio'
GROUP BY w.price_date, l.limit_id
UNION ALL
-- BN 90 para 10(a): the largest single underlying CIS portfolio, and how many underlying portfolios are held
SELECT w.price_date, l.limit_id,
  CASE WHEN l.dimension = 'largest_cis' THEN MAX(w.w_eod)
       ELSE CAST(COUNT(DISTINCT CASE WHEN w.w_eod > 0 THEN w.instrument_id END) AS DOUBLE) END AS exposure
FROM gold_weights_daily w
JOIN ref_instruments i ON i.instrument_id = w.instrument_id AND i.is_cis
JOIN ref_limits l ON l.dimension IN ('largest_cis', 'cis_count')
WHERE w.side = 'portfolio'
GROUP BY w.price_date, l.limit_id, l.dimension;

CREATE OR REPLACE TABLE gold_compliance_daily AS
SELECT d.price_date, l.limit_id, l.regime, l.rule_name, l.kind, l.unit, l.limit_value, COALESCE(e.exposure, 0) AS exposure,
  CASE
    WHEN l.kind = 'max' AND COALESCE(e.exposure, 0) > l.limit_value THEN 'BREACH'
    WHEN l.kind = 'max' AND COALESCE(e.exposure, 0) > l.limit_value - l.warn_buffer THEN 'WARN'
    WHEN l.kind = 'min' AND COALESCE(e.exposure, 0) < l.limit_value THEN 'BREACH'
    WHEN l.kind = 'min' AND COALESCE(e.exposure, 0) < l.limit_value + l.warn_buffer THEN 'WARN'
    ELSE 'PASS' END AS status
FROM (SELECT DISTINCT price_date FROM gold_weights_daily) d
CROSS JOIN ref_limits l
LEFT JOIN gold_exposure_daily e ON e.price_date = d.price_date AND e.limit_id = l.limit_id;
