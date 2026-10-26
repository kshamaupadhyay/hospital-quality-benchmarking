"""Builds the hospital quality database from the raw CMS Provider Data files.

Steps:
1. Load the three raw CSVs into staging tables (all text, exactly as published).
2. Standardize: typed columns, 'Not Available' -> NULL, consistent comparison labels.
3. Write a star schema: dim_hospital, dim_measure, fact_measure_score.
4. Run the validation checks (src/validate.py); stop if any critical check fails.
5. Run the benchmarking SQL (sql/benchmark.sql) and export outputs and charts.

Run from the repo root:  .venv/bin/python src/build.py
"""
from pathlib import Path
import duckdb

from validate import run_checks
from report import export_outputs

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "hospital_quality.duckdb"

RAW_FILES = {
    "stg_general": "Hospital_General_Information.csv",
    "stg_unplanned": "Unplanned_Hospital_Visits-Hospital.csv",
    "stg_complications": "Complications_and_Deaths-Hospital.csv",
}

# CMS publishes the same comparison result with different capitalization and wording
# depending on the measure family. Map every published label to one standard category.
COMPARISON_MAP = {
    "better than the national rate": "Better",
    "better than the national value": "Better",
    "better than expected": "Better",
    "no different than the national rate": "No Different",
    "no different than the national value": "No Different",
    "no different than expected": "No Different",
    "worse than the national rate": "Worse",
    "worse than the national value": "Worse",
    "worse than expected": "Worse",
    "number of cases too small": "Too Few Cases",
    "not available": "Not Available",
}

# Measures used for benchmarking. Lower is better for all of them.
MEASURE_DOMAINS = {
    "READM_30_AMI": "Readmission", "READM_30_HF": "Readmission", "READM_30_PN": "Readmission",
    "READM_30_COPD": "Readmission", "READM_30_HIP_KNEE": "Readmission", "READM_30_CABG": "Readmission",
    "MORT_30_AMI": "Mortality", "MORT_30_HF": "Mortality", "MORT_30_PN": "Mortality",
    "MORT_30_COPD": "Mortality", "MORT_30_STK": "Mortality", "MORT_30_CABG": "Mortality",
    "PSI_90": "Patient Safety", "COMP_HIP_KNEE": "Complications",
}


def load_staging(con):
    for table, fname in RAW_FILES.items():
        con.execute(f"""
            CREATE OR REPLACE TABLE {table} AS
            SELECT * FROM read_csv('{RAW / fname}', all_varchar = true, header = true)
        """)


def build_model(con):
    con.execute("""
        CREATE OR REPLACE TABLE dim_hospital AS
        SELECT
            "Facility ID"                       AS facility_id,
            "Facility Name"                     AS facility_name,
            "City/Town"                         AS city,
            "State"                             AS state,
            "ZIP Code"                          AS zip_code,
            "County/Parish"                     AS county,
            "Hospital Type"                     AS hospital_type,
            "Hospital Ownership"                AS ownership,
            "Emergency Services" = 'Yes'        AS has_emergency_services,
            TRY_CAST(NULLIF("Hospital overall rating", 'Not Available') AS INTEGER) AS star_rating
        FROM stg_general
    """)

    con.execute("CREATE OR REPLACE TEMP TABLE comparison_map (raw_label VARCHAR, comparison VARCHAR)")
    con.executemany("INSERT INTO comparison_map VALUES (?, ?)", list(COMPARISON_MAP.items()))
    con.execute("CREATE OR REPLACE TEMP TABLE measure_domain (measure_id VARCHAR, domain VARCHAR)")
    con.executemany("INSERT INTO measure_domain VALUES (?, ?)", list(MEASURE_DOMAINS.items()))

    union_sql = " UNION ALL ".join(
        f"""SELECT "Facility ID", "Measure ID", "Measure Name", "Compared to National", "Denominator",
                   "Score", "Lower Estimate", "Higher Estimate", "Footnote", "Start Date", "End Date",
                   '{src}' AS source_file
            FROM {src}"""
        for src in ("stg_unplanned", "stg_complications")
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE fact_measure_score AS
        WITH raw AS ({union_sql})
        SELECT
            r."Facility ID"                                             AS facility_id,
            r."Measure ID"                                              AS measure_id,
            COALESCE(m.comparison, 'UNMAPPED: ' || r."Compared to National") AS comparison,
            r."Compared to National"                                    AS comparison_raw,
            TRY_CAST(NULLIF(r."Denominator", 'Not Available') AS INTEGER)     AS denominator,
            TRY_CAST(NULLIF(r."Score", 'Not Available') AS DOUBLE)            AS score,
            TRY_CAST(NULLIF(r."Lower Estimate", 'Not Available') AS DOUBLE)   AS lower_estimate,
            TRY_CAST(NULLIF(r."Higher Estimate", 'Not Available') AS DOUBLE)  AS higher_estimate,
            NULLIF(r."Footnote", '')                                    AS footnote,
            STRPTIME(r."Start Date", '%m/%d/%Y')::DATE                  AS period_start,
            STRPTIME(r."End Date", '%m/%d/%Y')::DATE                    AS period_end,
            r.source_file
        FROM raw r
        LEFT JOIN comparison_map m ON lower(r."Compared to National") = m.raw_label
    """)

    con.execute("""
        CREATE OR REPLACE TABLE dim_measure AS
        SELECT
            f."Measure ID"                         AS measure_id,
            any_value(f."Measure Name")            AS measure_name,
            COALESCE(any_value(d.domain), 'Other') AS domain,
            any_value(d.domain) IS NOT NULL        AS in_benchmark,
            min(STRPTIME(f."Start Date", '%m/%d/%Y')::DATE) AS period_start,
            max(STRPTIME(f."End Date", '%m/%d/%Y')::DATE)   AS period_end
        FROM (SELECT * FROM stg_unplanned UNION ALL BY NAME SELECT * FROM stg_complications) f
        LEFT JOIN measure_domain d ON f."Measure ID" = d.measure_id
        GROUP BY 1
    """)


def main():
    DB_PATH.unlink(missing_ok=True)
    con = duckdb.connect(str(DB_PATH))
    load_staging(con)
    build_model(con)

    results = run_checks(con)
    failed = results[(results["status"] == "FAIL") & (results["severity"] == "critical")]
    if not failed.empty:
        print(failed.to_string(index=False))
        raise SystemExit("Critical validation checks failed; outputs not produced.")

    con.execute((ROOT / "sql" / "benchmark.sql").read_text())
    export_outputs(con, results)
    con.close()
    print(f"Database written to {DB_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
