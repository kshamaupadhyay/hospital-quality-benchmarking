"""Checks the built database. Run after src/build.py:  .venv/bin/python tests/test_pipeline.py"""
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
con = duckdb.connect(str(ROOT / "data" / "hospital_quality.duckdb"), read_only=True)


def test_critical_checks_pass():
    dq = pd.read_csv(ROOT / "outputs" / "data_quality.csv")
    bad = dq[(dq["severity"] == "critical") & (dq["status"] != "PASS")]
    assert bad.empty, bad.to_string()


def test_sql_median_matches_pandas():
    # Recompute the US peer median for every measure in pandas and compare to the SQL table.
    scores = con.execute("""
        SELECT f.measure_id, f.score FROM fact_measure_score f
        JOIN dim_hospital h USING (facility_id) JOIN dim_measure m USING (measure_id)
        WHERE h.hospital_type = 'Acute Care Hospitals' AND m.in_benchmark AND f.score IS NOT NULL
    """).df()
    expected = scores.groupby("measure_id")["score"].median().round(2)
    actual = con.execute("SELECT measure_id, us_median FROM measure_benchmark").df().set_index("measure_id")["us_median"]
    pd.testing.assert_series_equal(expected.sort_index(), actual.sort_index(), check_names=False)


def test_scorecard_covers_only_ma_acute_care():
    bad = con.execute("""
        SELECT count(*) FROM ma_hospital_scorecard s JOIN dim_hospital h USING (facility_id)
        WHERE h.state <> 'MA' OR h.hospital_type <> 'Acute Care Hospitals'
    """).fetchone()[0]
    assert bad == 0


def test_percentiles_in_range():
    lo, hi = con.execute("SELECT min(pct_better_than_us), max(pct_better_than_us) FROM ma_hospital_scorecard").fetchone()
    assert 0 <= lo and hi <= 100


def test_raw_values_survive_standardization():
    # Spot-check: a typed score must equal the raw published text for the same row.
    row = con.execute("""
        SELECT f.score, r."Score" FROM fact_measure_score f
        JOIN stg_unplanned r ON r."Facility ID" = f.facility_id AND r."Measure ID" = f.measure_id
        WHERE f.score IS NOT NULL LIMIT 1
    """).fetchone()
    assert abs(row[0] - float(row[1])) < 1e-9


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS  {name}")
    print("ALL TESTS PASSED")
