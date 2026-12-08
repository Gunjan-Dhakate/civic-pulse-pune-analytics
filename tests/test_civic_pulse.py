from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from generate_datasets import generate_raw_datasets
from etl_pipeline import run_etl
from analyze_and_build_dashboard import analyze_and_build


def test_civic_pulse_end_to_end():
    generate_raw_datasets(ROOT / "data" / "raw", seed=42)
    counts = run_etl(ROOT)
    assert counts["dim_zone_rows"] == 10
    assert counts["fact_aqi_rows"] == 2100
    assert counts["fact_accidents_rows"] == 2100

    summary = analyze_and_build(ROOT)
    assert summary["total_zones"] == 10
    assert summary["high_aqi_mean_daily_accidents"] > summary["normal_aqi_mean_daily_accidents"]
    assert summary["spearman_pm25_vs_visibility_rho"] < 0
    assert (ROOT / "reports" / "civic_pulse_dashboard.html").exists()
    assert (ROOT / "data" / "processed" / "mart_zone_risk.csv").exists()

    with sqlite3.connect(ROOT / "data" / "civic_pulse.db") as conn:
        n = conn.execute("SELECT COUNT(*) FROM fact_aqi_daily").fetchone()[0]
        assert n == 2100
