# Data dictionary

Generated from the DuckDB database by `src/build.py`. Source: CMS Provider Data Catalog.

## `dim_hospital`

| Column | Type | Description |
|---|---|---|
| facility_id | VARCHAR | CMS Certification Number (CCN), 6 characters |
| facility_name | VARCHAR | Hospital name as registered with CMS |
| city | VARCHAR | City or town of the hospital |
| state | VARCHAR | Two-letter state code |
| zip_code | VARCHAR | 5-digit ZIP code |
| county | VARCHAR | County or parish |
| hospital_type | VARCHAR | CMS hospital type, e.g. Acute Care Hospitals, Critical Access Hospitals, Childrens |
| ownership | VARCHAR | Ownership category, e.g. Voluntary non-profit - Private |
| has_emergency_services | BOOLEAN | True if the hospital provides emergency services |
| star_rating | INTEGER | CMS overall hospital star rating, 1-5; NULL when not rated |

Rows: 5,419

## `dim_measure`

| Column | Type | Description |
|---|---|---|
| measure_id | VARCHAR | CMS measure identifier, e.g. READM_30_HF |
| measure_name | VARCHAR | CMS measure description |
| domain | VARCHAR | Readmission, Mortality, Patient Safety, Complications, or Other |
| in_benchmark | BOOLEAN | True when the measure is included in benchmarking (lower is better) |
| period_start | DATE | First day of the measurement period |
| period_end | DATE | Last day of the measurement period |

Rows: 34

## `fact_measure_score`

| Column | Type | Description |
|---|---|---|
| facility_id | VARCHAR | CMS Certification Number (CCN), 6 characters |
| measure_id | VARCHAR | CMS measure identifier, e.g. READM_30_HF |
| comparison | VARCHAR | Standardized CMS comparison: Better, No Different, Worse, Too Few Cases, Not Available |
| comparison_raw | VARCHAR | Comparison label exactly as published by CMS |
| denominator | INTEGER | Number of eligible cases or patients behind the score |
| score | DOUBLE | Published measure value; NULL where CMS shows 'Not Available' |
| lower_estimate | DOUBLE | Lower bound of the CMS interval estimate |
| higher_estimate | DOUBLE | Upper bound of the CMS interval estimate |
| footnote | VARCHAR | CMS footnote codes explaining missing or qualified values |
| period_start | DATE | First day of the measurement period |
| period_end | DATE | Last day of the measurement period |
| source_file | VARCHAR | Staging table the row was loaded from |

Rows: 162,860

## `measure_benchmark`

| Column | Type | Description |
|---|---|---|
| domain | VARCHAR | Readmission, Mortality, Patient Safety, Complications, or Other |
| measure_id | VARCHAR | CMS measure identifier, e.g. READM_30_HF |
| measure_name | VARCHAR | CMS measure description |
| us_hospitals_reporting | BIGINT | US acute care hospitals with a score for the measure |
| us_p25 | DOUBLE | US peer 25th percentile |
| us_median | DOUBLE | US peer median |
| us_p75 | DOUBLE | US peer 75th percentile |
| ma_hospitals_reporting | BIGINT | Massachusetts acute care hospitals with a score |
| ma_median | DOUBLE | Massachusetts median |
| ma_minus_us | DOUBLE | Massachusetts median minus US median; negative is better |

Rows: 14

## `ma_hospital_scorecard`

| Column | Type | Description |
|---|---|---|
| facility_name | VARCHAR | Hospital name as registered with CMS |
| city | VARCHAR | City or town of the hospital |
| facility_id | VARCHAR | CMS Certification Number (CCN), 6 characters |
| domain | VARCHAR | Readmission, Mortality, Patient Safety, Complications, or Other |
| measure_id | VARCHAR | CMS measure identifier, e.g. READM_30_HF |
| score | DOUBLE | Published measure value; NULL where CMS shows 'Not Available' |
| us_median | DOUBLE | US peer median |
| diff_vs_us_median | DOUBLE | Hospital score minus US peer median; negative is better |
| pct_better_than_us | DOUBLE | Share of US acute care peers with a worse (higher) score, 0-100 |
| cms_comparison | VARCHAR | Standardized CMS comparison to national |
| denominator | INTEGER | Number of eligible cases or patients behind the score |

Rows: 577

## `ma_hospital_summary`

| Column | Type | Description |
|---|---|---|
| facility_id | VARCHAR | CMS Certification Number (CCN), 6 characters |
| facility_name | VARCHAR | Hospital name as registered with CMS |
| city | VARCHAR | City or town of the hospital |
| ownership | VARCHAR | Ownership category, e.g. Voluntary non-profit - Private |
| star_rating | INTEGER | CMS overall hospital star rating, 1-5; NULL when not rated |
| benchmark_measures_reported | BIGINT | Number of benchmark measures with a score |
| avg_pct_better_than_us | DOUBLE | Average percentile across reported benchmark measures |
| cms_better_count | BIGINT | Measures CMS rates better than national |
| cms_worse_count | BIGINT | Measures CMS rates worse than national |
| review_flag | VARCHAR | Review, No flags, or Insufficient data (fewer than 3 measures) |

Rows: 55

## `star_rating_distribution`

| Column | Type | Description |
|---|---|---|
| star_rating | VARCHAR | CMS overall hospital star rating, 1-5; NULL when not rated |
| ma_hospitals | BIGINT | Massachusetts acute care hospitals with this rating |
| ma_pct | DOUBLE | Share of Massachusetts acute care hospitals, % |
| us_hospitals | BIGINT | US acute care hospitals with this rating |
| us_pct | DOUBLE | Share of US acute care hospitals, % |

Rows: 6
