"""Exports benchmark tables, the data-quality report, the data dictionary, and charts."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
CHARTS = OUT / "charts"

TABLES = ["measure_benchmark", "ma_hospital_scorecard", "ma_hospital_summary", "star_rating_distribution"]

COLUMN_NOTES = {
    "facility_id": "CMS Certification Number (CCN), 6 characters",
    "facility_name": "Hospital name as registered with CMS",
    "city": "City or town of the hospital",
    "state": "Two-letter state code",
    "zip_code": "5-digit ZIP code",
    "county": "County or parish",
    "hospital_type": "CMS hospital type, e.g. Acute Care Hospitals, Critical Access Hospitals, Childrens",
    "ownership": "Ownership category, e.g. Voluntary non-profit - Private",
    "has_emergency_services": "True if the hospital provides emergency services",
    "star_rating": "CMS overall hospital star rating, 1-5; NULL when not rated",
    "measure_id": "CMS measure identifier, e.g. READM_30_HF",
    "measure_name": "CMS measure description",
    "domain": "Readmission, Mortality, Patient Safety, Complications, or Other",
    "period_start": "First day of the measurement period",
    "period_end": "Last day of the measurement period",
    "footnote": "CMS footnote codes explaining missing or qualified values",
    "source_file": "Staging table the row was loaded from",
    "us_hospitals_reporting": "US acute care hospitals with a score for the measure",
    "us_p25": "US peer 25th percentile",
    "us_median": "US peer median",
    "us_p75": "US peer 75th percentile",
    "ma_hospitals_reporting": "Massachusetts acute care hospitals with a score",
    "ma_median": "Massachusetts median",
    "ma_minus_us": "Massachusetts median minus US median; negative is better",
    "cms_comparison": "Standardized CMS comparison to national",
    "benchmark_measures_reported": "Number of benchmark measures with a score",
    "avg_pct_better_than_us": "Average percentile across reported benchmark measures",
    "cms_better_count": "Measures CMS rates better than national",
    "cms_worse_count": "Measures CMS rates worse than national",
    "review_flag": "Review, No flags, or Insufficient data (fewer than 3 measures)",
    "ma_hospitals": "Massachusetts acute care hospitals with this rating",
    "ma_pct": "Share of Massachusetts acute care hospitals, %",
    "us_hospitals": "US acute care hospitals with this rating",
    "us_pct": "Share of US acute care hospitals, %",
    "score": "Published measure value; NULL where CMS shows 'Not Available'",
    "comparison": "Standardized CMS comparison: Better, No Different, Worse, Too Few Cases, Not Available",
    "comparison_raw": "Comparison label exactly as published by CMS",
    "denominator": "Number of eligible cases or patients behind the score",
    "lower_estimate": "Lower bound of the CMS interval estimate",
    "higher_estimate": "Upper bound of the CMS interval estimate",
    "pct_better_than_us": "Share of US acute care peers with a worse (higher) score, 0-100",
    "diff_vs_us_median": "Hospital score minus US peer median; negative is better",
    "in_benchmark": "True when the measure is included in benchmarking (lower is better)",
}


def write_data_dictionary(con):
    lines = ["# Data dictionary", "",
             "Generated from the DuckDB database by `src/build.py`. Source: CMS Provider Data Catalog.", ""]
    for table in ["dim_hospital", "dim_measure", "fact_measure_score"] + TABLES:
        lines += [f"## `{table}`", "", "| Column | Type | Description |", "|---|---|---|"]
        for name, ctype in con.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = ? ORDER BY ordinal_position", [table]
        ).fetchall():
            lines.append(f"| {name} | {ctype} | {COLUMN_NOTES.get(name, '')} |")
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        lines += ["", f"Rows: {n:,}", ""]
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "data_dictionary.md").write_text("\n".join(lines))


def chart_ma_vs_us(con):
    df = con.execute("""
        SELECT measure_id, us_p25, us_median, us_p75, ma_median
        FROM measure_benchmark
        WHERE measure_id LIKE 'READM_30_%' OR measure_id LIKE 'MORT_30_%'
        ORDER BY measure_id
    """).df()
    fig, ax = plt.subplots(figsize=(9, 5))
    y = range(len(df))
    ax.hlines(y, df["us_p25"], df["us_p75"], color="#c9d3e3", linewidth=8, label="US middle 50% (p25-p75)")
    ax.scatter(df["us_median"], y, color="#1f3864", zorder=3, label="US median")
    ax.scatter(df["ma_median"], y, color="#d9822b", marker="D", zorder=4, label="Massachusetts median")
    ax.set_yticks(list(y), df["measure_id"])
    ax.set_xlabel("Risk-standardized rate (%) — lower is better")
    ax.set_title("30-day readmission and mortality: Massachusetts vs. US acute care hospitals")
    ax.legend(loc="lower right", frameon=False)
    fig.tight_layout()
    fig.savefig(CHARTS / "ma_vs_us_readmission_mortality.png", dpi=150)
    plt.close(fig)


def chart_star_ratings(con):
    df = con.execute("SELECT * FROM star_rating_distribution WHERE star_rating <> 'Not rated' ORDER BY star_rating").df()
    fig, ax = plt.subplots(figsize=(7, 4))
    x = range(len(df))
    ax.bar([i - 0.2 for i in x], df["us_pct"], width=0.4, color="#c9d3e3", label="US")
    ax.bar([i + 0.2 for i in x], df["ma_pct"], width=0.4, color="#d9822b", label="Massachusetts")
    ax.set_xticks(list(x), [f"{s} star" for s in df["star_rating"]])
    ax.set_ylabel("% of acute care hospitals (incl. not rated)")
    ax.set_title("CMS overall star ratings")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(CHARTS / "star_rating_distribution.png", dpi=150)
    plt.close(fig)


def chart_scorecard_heatmap(con):
    df = con.execute("""
        SELECT s.facility_name, s.measure_id, s.pct_better_than_us
        FROM ma_hospital_scorecard s
        JOIN ma_hospital_summary h USING (facility_id)
        WHERE h.benchmark_measures_reported >= 8
          AND (s.measure_id LIKE 'READM_30_%' OR s.measure_id LIKE 'MORT_30_%' OR s.measure_id = 'PSI_90')
    """).df()
    grid = df.pivot(index="facility_name", columns="measure_id", values="pct_better_than_us")
    grid = grid.loc[grid.mean(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(11, max(6, 0.28 * len(grid))))
    im = ax.imshow(grid.values, aspect="auto", cmap="RdYlGn", vmin=0, vmax=100)
    ax.set_xticks(range(len(grid.columns)), grid.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(grid.index)), [n.title()[:38] for n in grid.index], fontsize=7)
    ax.set_title("Massachusetts hospitals: percentile vs. US peers (green = better than most)")
    fig.colorbar(im, ax=ax, label="% of US peers this hospital outperforms")
    fig.tight_layout()
    fig.savefig(CHARTS / "ma_hospital_scorecard_heatmap.png", dpi=150)
    plt.close(fig)


def export_outputs(con, check_results):
    CHARTS.mkdir(parents=True, exist_ok=True)
    check_results.to_csv(OUT / "data_quality.csv", index=False)
    for table in TABLES:
        con.execute(f"COPY {table} TO '{OUT / (table + '.csv')}' (HEADER)")
    write_data_dictionary(con)
    chart_ma_vs_us(con)
    chart_star_ratings(con)
    chart_scorecard_heatmap(con)
