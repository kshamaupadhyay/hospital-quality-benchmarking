-- Benchmarking tables. Peer group: CMS "Acute Care Hospitals" nationwide.
-- For every benchmark measure, lower scores are better.

-- 1. National and Massachusetts distribution for each measure
CREATE OR REPLACE TABLE measure_benchmark AS
WITH peer AS (
    SELECT f.*, h.state
    FROM fact_measure_score f
    JOIN dim_hospital h USING (facility_id)
    JOIN dim_measure m USING (measure_id)
    WHERE h.hospital_type = 'Acute Care Hospitals'
      AND m.in_benchmark
      AND f.score IS NOT NULL
)
SELECT
    m.domain,
    p.measure_id,
    m.measure_name,
    count(*)                                              AS us_hospitals_reporting,
    round(quantile_cont(p.score, 0.25), 2)                AS us_p25,
    round(median(p.score), 2)                             AS us_median,
    round(quantile_cont(p.score, 0.75), 2)                AS us_p75,
    count(*) FILTER (WHERE p.state = 'MA')                AS ma_hospitals_reporting,
    round(median(p.score) FILTER (WHERE p.state = 'MA'), 2) AS ma_median,
    round(median(p.score) FILTER (WHERE p.state = 'MA') - median(p.score), 2) AS ma_minus_us
FROM peer p
JOIN dim_measure m USING (measure_id)
GROUP BY m.domain, p.measure_id, m.measure_name
ORDER BY m.domain, p.measure_id;

-- 2. Massachusetts hospital x measure scorecard
--    pct_better_than_us: share of US peer hospitals with a worse (higher) score.
CREATE OR REPLACE TABLE ma_hospital_scorecard AS
WITH ranked AS (
    SELECT
        f.facility_id,
        f.measure_id,
        f.score,
        f.comparison,
        f.denominator,
        h.state,
        round(100 * percent_rank() OVER (PARTITION BY f.measure_id ORDER BY f.score DESC), 1) AS pct_better_than_us
    FROM fact_measure_score f
    JOIN dim_hospital h USING (facility_id)
    JOIN dim_measure m USING (measure_id)
    WHERE h.hospital_type = 'Acute Care Hospitals'
      AND m.in_benchmark
      AND f.score IS NOT NULL
)
SELECT
    h.facility_name,
    h.city,
    r.facility_id,
    m.domain,
    r.measure_id,
    r.score,
    b.us_median,
    round(r.score - b.us_median, 2) AS diff_vs_us_median,
    r.pct_better_than_us,
    r.comparison                    AS cms_comparison,
    r.denominator
FROM ranked r
JOIN dim_hospital h USING (facility_id)
JOIN dim_measure m USING (measure_id)
JOIN measure_benchmark b USING (measure_id)
WHERE r.state = 'MA'
ORDER BY h.facility_name, m.domain, r.measure_id;

-- 3. One row per Massachusetts acute care hospital
CREATE OR REPLACE TABLE ma_hospital_summary AS
SELECT
    h.facility_id,
    h.facility_name,
    h.city,
    h.ownership,
    h.star_rating,
    count(s.measure_id)                                     AS benchmark_measures_reported,
    round(avg(s.pct_better_than_us), 1)                     AS avg_pct_better_than_us,
    count(*) FILTER (WHERE s.cms_comparison = 'Better')     AS cms_better_count,
    count(*) FILTER (WHERE s.cms_comparison = 'Worse')      AS cms_worse_count,
    CASE
        WHEN count(s.measure_id) < 3 THEN 'Insufficient data'
        WHEN count(*) FILTER (WHERE s.cms_comparison = 'Worse') > 0 THEN 'Review'
        ELSE 'No flags'
    END                                                     AS review_flag
FROM dim_hospital h
LEFT JOIN ma_hospital_scorecard s USING (facility_id)
WHERE h.state = 'MA' AND h.hospital_type = 'Acute Care Hospitals'
GROUP BY ALL
ORDER BY avg_pct_better_than_us DESC NULLS LAST;

-- 4. Star rating distribution, Massachusetts vs. US acute care hospitals
CREATE OR REPLACE TABLE star_rating_distribution AS
SELECT
    COALESCE(CAST(star_rating AS VARCHAR), 'Not rated') AS star_rating,
    count(*) FILTER (WHERE state = 'MA')                AS ma_hospitals,
    round(100.0 * count(*) FILTER (WHERE state = 'MA') / sum(count(*) FILTER (WHERE state = 'MA')) OVER (), 1) AS ma_pct,
    count(*)                                            AS us_hospitals,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1)  AS us_pct
FROM dim_hospital
WHERE hospital_type = 'Acute Care Hospitals'
GROUP BY 1
ORDER BY 1;
