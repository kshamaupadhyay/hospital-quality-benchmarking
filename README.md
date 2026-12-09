# Hospital Quality Benchmarking: Massachusetts vs. US

**Portfolio project | Healthcare Data & Reporting Analyst**

A reproducible reporting pipeline built on public CMS hospital quality data. It loads the raw files into a structured DuckDB database, runs 15 standardized validation checks before anything is reported, and benchmarks all 55 Massachusetts acute care hospitals against 3,107 US acute care peers on 30-day readmission, 30-day mortality, complications and patient safety measures.

> **Data:** CMS Provider Data Catalog, *Hospital General Information* (July 2026 release), *Unplanned Hospital Visits* and *Complications and Deaths* (September 2026 releases). Public, hospital-level data; no patient-level information. Measurement periods run from 2022 to mid-2025, depending on the measure.

## Key findings

![Massachusetts vs. US](outputs/charts/ma_vs_us_readmission_mortality.png)

| Measure (lower is better) | US median | MA median | MA − US |
|---|---|---|---|
| Pneumonia 30-day mortality | 14.9% | 13.3% | **−1.6 pts** |
| Heart failure 30-day mortality | 10.9% | 9.8% | **−1.1 pts** |
| COPD 30-day mortality | 8.5% | 7.5% | **−1.0 pts** |
| Pneumonia 30-day readmission | 17.3% | 18.0% | **+0.7 pts** |
| Heart failure 30-day readmission | 21.3% | 21.9% | **+0.6 pts** |
| COPD 30-day readmission | 19.8% | 20.15% | **+0.35 pts** |

1. **Massachusetts hospitals have lower mortality but higher readmissions than the US median.** Patients are more likely to survive the 30 days after a heart failure, pneumonia or COPD admission, but more likely to be readmitted. Readmission is the area to examine first.
2. **The state is more polarized on star ratings.** 14.5% of Massachusetts acute care hospitals have 5 stars (US: 9.3%), but 25.5% have 2 stars (US: 18.4%).
3. **3 of 55 hospitals are flagged for review** because CMS rates at least one measure *worse than the national rate*. 5 hospitals report too few measures to benchmark.

![Scorecard heatmap](outputs/charts/ma_hospital_scorecard_heatmap.png)

*Each cell shows the share of US peers a hospital outperforms on that measure. Blank cells are measures the hospital does not report (too few cases or not applicable).*

## Pipeline

```
data/raw/*.csv ──► staging tables (text, as published)
                 ──► standardize: types, 'Not Available' → NULL, comparison labels
                 ──► star schema: dim_hospital · dim_measure · fact_measure_score
                 ──► 15 validation checks (stop on any critical failure)
                 ──► sql/benchmark.sql ──► outputs/*.csv, charts, docs/data_dictionary.md
```

| File | What it does |
|---|---|
| `src/download.py` | Looks up each dataset's current release in the CMS metastore and downloads it |
| `src/build.py` | Builds the DuckDB database, runs validation, then benchmarking and exports |
| `src/validate.py` | The standardized validation checks |
| `sql/benchmark.sql` | Peer benchmarks, Massachusetts scorecard, hospital summary, star distribution |
| `src/report.py` | CSV exports, generated data dictionary, charts |
| `tests/test_pipeline.py` | Confirms critical checks pass and SQL results match an independent pandas recalculation |

### Database

| Table | Grain | Rows |
|---|---|---|
| `dim_hospital` | one row per hospital (CMS Certification Number) | 5,419 |
| `dim_measure` | one row per quality measure | 34 |
| `fact_measure_score` | one row per hospital × measure | 162,860 |

Column definitions are in [`docs/data_dictionary.md`](docs/data_dictionary.md), which is regenerated on every build.

## Data validation

Every build runs the checks in `src/validate.py` and writes the results to [`outputs/data_quality.csv`](outputs/data_quality.csv). Critical failures stop the pipeline before any report is produced.

- **Keys:** facility IDs unique and correctly formatted; every score links to a hospital; one row per hospital and measure.
- **Completeness:** fact rows reconcile exactly to raw rows loaded; every non-numeric score is a documented "Not Available".
- **Validity:** star ratings 1–5; rates between 0 and 100; denominators non-negative; measurement periods ordered; scores inside their interval estimates.
- **Consistency:** every published comparison label maps to a standard category.

**What validation caught:** CMS publishes the hospital's comparison to the national result using **12 different label variants**. The capitalization differs ("Number of Cases Too Small" vs. "Number of cases too small"), and so does the wording ("…National Rate", "…National Value", "…than expected"). On the first build, the consistency check failed on 2,908 PSI 90 rows labeled "…National Value". The pipeline now maps all 12 variants to 5 standard categories (Better, No Different, Worse, Too Few Cases, Not Available). Without this step, any count of hospitals "worse than national" would have been silently understated.

## Methodology

- **Peer group:** CMS "Acute Care Hospitals" nationwide (3,107). Critical access, psychiatric, VA, DoD and children's hospitals are excluded so that comparisons are like for like.
- **Benchmarks:** for each measure, the US 25th percentile, median and 75th percentile across hospitals reporting a score, plus the Massachusetts median.
- **Percentile:** `pct_better_than_us` is the share of US peers with a worse (higher) score, using `percent_rank()`.
- **Review flag:** "Review" if CMS rates any benchmark measure *worse than national*; "Insufficient data" if fewer than 3 benchmark measures are reported.

## Limitations

- **Pediatrics:** these CMS measures cover mainly Medicare (adult) patients. Children's hospitals, including Boston Children's Hospital, appear in the data with no scores. Pediatric benchmarking relies on sources such as the Children's Hospital Association's PHIS database instead.
- **Uncertainty:** scores are CMS risk-standardized rates. Small differences between hospitals may not be statistically meaningful, so CMS's own comparison column is shown alongside every percentile.
- **Timing:** measurement periods differ by measure (for example, readmissions July 2023–June 2025), so the results describe past performance.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/download.py        # ~43 MB from data.cms.gov
.venv/bin/python src/build.py           # database, validation, outputs
.venv/bin/python tests/test_pipeline.py
```

## Suggested Power BI / Tableau pages

Import the CSVs in `outputs/`:
1. **State overview:** the measure benchmark table with a US middle-50% band and the Massachusetts median.
2. **Hospital scorecard:** the hospital × measure matrix colored by `pct_better_than_us`, with slicers for domain and city.
3. **Review list:** `ma_hospital_summary` filtered to Review, drilling into the measures CMS rates worse than national.

Keep the data dictionary definitions available in tooltips, so clinical and administrative readers can interpret each measure.

---

Built by [Kshama Upadhyay](https://github.com/kshamaupadhyay).
