"""Standardized data validation checks, run on every build before anything is reported.

Each check returns the number of failing rows. 'critical' failures stop the pipeline; 'warning' results are reported in
outputs/data_quality.csv but do not block outputs; 'info' rows are counts for context.
"""
import pandas as pd

CHECKS = [
    # (check_id, severity, description, SQL returning the count of failing rows)
    ("HOSP_ID_UNIQUE", "critical", "Each facility ID appears once in dim_hospital",
     "SELECT count(*) - count(DISTINCT facility_id) FROM dim_hospital"),
    ("HOSP_ID_FORMAT", "critical", "Facility IDs are 6-character CMS Certification Numbers",
     "SELECT count(*) FROM dim_hospital WHERE length(facility_id) <> 6"),
    ("STATE_VALID", "critical", "State codes are 2 uppercase letters",
     "SELECT count(*) FROM dim_hospital WHERE NOT regexp_matches(state, '^[A-Z]{2}$')"),
    ("STAR_RANGE", "critical", "Star ratings are 1-5 when present",
     "SELECT count(*) FROM dim_hospital WHERE star_rating IS NOT NULL AND star_rating NOT BETWEEN 1 AND 5"),
    ("STAR_UNPARSED", "critical", "Every star rating is either a number or 'Not Available'",
     """SELECT count(*) FROM stg_general g JOIN dim_hospital h ON g."Facility ID" = h.facility_id
        WHERE h.star_rating IS NULL AND g."Hospital overall rating" <> 'Not Available'"""),
    ("FACT_ORPHAN", "critical", "Every score row links to a hospital in dim_hospital",
     "SELECT count(*) FROM fact_measure_score f LEFT JOIN dim_hospital h USING (facility_id) WHERE h.facility_id IS NULL"),
    ("FACT_DUPLICATE", "critical", "One row per facility and measure",
     "SELECT count(*) - count(DISTINCT facility_id || '|' || measure_id) FROM fact_measure_score"),
    ("ROWCOUNT_RECONCILES", "critical", "Fact rows equal raw rows loaded (no rows dropped or duplicated)",
     "SELECT abs((SELECT count(*) FROM stg_unplanned) + (SELECT count(*) FROM stg_complications) - (SELECT count(*) FROM fact_measure_score))"),
    ("SCORE_UNPARSED", "critical", "Every score is either numeric or 'Not Available'",
     """SELECT count(*) FROM fact_measure_score f
        JOIN (SELECT "Facility ID" fid, "Measure ID" mid, "Score" s FROM stg_unplanned
              UNION ALL SELECT "Facility ID", "Measure ID", "Score" FROM stg_complications) r
          ON r.fid = f.facility_id AND r.mid = f.measure_id
        WHERE f.score IS NULL AND r.s <> 'Not Available'"""),
    ("COMPARISON_MAPPED", "critical", "Every 'Compared to National' label maps to a standard category",
     "SELECT count(*) FROM fact_measure_score WHERE comparison LIKE 'UNMAPPED:%'"),
    ("PERIOD_ORDER", "critical", "Measurement period start is before end",
     "SELECT count(*) FROM fact_measure_score WHERE period_start >= period_end"),
    ("DENOM_NONNEGATIVE", "critical", "Denominators are not negative",
     "SELECT count(*) FROM fact_measure_score WHERE denominator < 0"),
    ("CI_BRACKETS_SCORE", "warning", "Score lies within its lower and higher estimate",
     """SELECT count(*) FROM fact_measure_score
        WHERE score IS NOT NULL AND lower_estimate IS NOT NULL AND higher_estimate IS NOT NULL
          AND NOT (lower_estimate <= score AND score <= higher_estimate)"""),
    ("RATE_RANGE", "warning", "Readmission and mortality rates are between 0 and 100",
     """SELECT count(*) FROM fact_measure_score
        WHERE (measure_id LIKE 'READM_30_%' OR measure_id LIKE 'MORT_30_%')
          AND score IS NOT NULL AND score NOT BETWEEN 0 AND 100"""),
    ("SCORE_WITHOUT_COMPARISON", "info", "Rows with a score but no CMS national comparison (count for context)",
     "SELECT count(*) FROM fact_measure_score WHERE score IS NOT NULL AND comparison = 'Not Available'"),
]


def run_checks(con):
    rows = []
    for check_id, severity, description, sql in CHECKS:
        failing = con.execute(sql).fetchone()[0]
        rows.append({
            "check_id": check_id,
            "severity": severity,
            "description": description,
            "failing_rows": int(failing),
            "status": "INFO" if severity == "info" else ("PASS" if failing == 0 else "FAIL"),
        })
    return pd.DataFrame(rows)
