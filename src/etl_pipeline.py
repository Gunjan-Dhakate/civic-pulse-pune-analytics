"""ETL pipeline: clean raw Pune AQI & road-accident CSVs, build SQLite star schema, and export Power BI CSVs."""

from __future__ import annotations

import sqlite3
from pathlib import Path
import pandas as pd


def _season_from_month(month: int) -> str:
    if month in (6, 7, 8, 9):
        return "Monsoon"
    if month in (10, 11, 12, 1, 2):
        return "Winter"
    return "Summer"


def run_etl(project_root: Path) -> dict[str, int]:
    """Load raw CSVs, validate & transform into star schema tables, write SQLite DB and processed CSVs."""
    raw_dir = project_root / "data" / "raw"
    processed_dir = project_root / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    db_path = project_root / "data" / "civic_pulse.db"

    zones_df = pd.read_csv(raw_dir / "pune_zones_reference.csv")
    aqi_df = pd.read_csv(raw_dir / "pune_aqi_daily.csv")
    acc_df = pd.read_csv(raw_dir / "pune_road_accidents.csv")

    # Clean & standardize
    aqi_df["date_key"] = pd.to_datetime(aqi_df["date"]).dt.strftime("%Y-%m-%d")
    acc_df["date_key"] = pd.to_datetime(acc_df["date"]).dt.strftime("%Y-%m-%d")
    aqi_df = aqi_df.drop_duplicates(subset=["date_key", "zone"]).dropna(subset=["aqi", "pm25"])
    acc_df = acc_df.drop_duplicates(subset=["date_key", "zone"]).dropna(subset=["accidents_count"])

    # Clip physical bounds
    aqi_df["aqi"] = aqi_df["aqi"].clip(0, 500).astype(int)
    acc_df["accidents_count"] = acc_df["accidents_count"].clip(lower=0).astype(int)
    acc_df["severe_injuries"] = acc_df["severe_injuries"].clip(lower=0).astype(int)
    acc_df["fatalities"] = acc_df["fatalities"].clip(lower=0).astype(int)

    # Dimension: dim_date
    all_dates = sorted(set(aqi_df["date_key"]).union(set(acc_df["date_key"])))
    dt_series = pd.to_datetime(all_dates)
    dim_date = pd.DataFrame(
        {
            "date_key": dt_series.strftime("%Y-%m-%d"),
            "year": dt_series.year,
            "month": dt_series.month,
            "month_name": dt_series.strftime("%b"),
            "day_of_week": dt_series.strftime("%a"),
            "is_weekend": (dt_series.dayofweek >= 5).astype(int),
            "season": [_season_from_month(m) for m in dt_series.month],
        }
    )

    zone_lookup = dict(zip(zones_df["zone_name"], zones_df["zone_id"]))
    aqi_df["zone_id"] = aqi_df["zone"].map(zone_lookup)
    acc_df["zone_id"] = acc_df["zone"].map(zone_lookup)

    fact_aqi = aqi_df[
        ["date_key", "zone_id", "pm25", "pm10", "no2", "so2", "co", "aqi", "aqi_category", "weather_condition"]
    ].copy()
    fact_acc = acc_df[
        [
            "date_key",
            "zone_id",
            "road_corridor",
            "junction_type",
            "accidents_count",
            "severe_injuries",
            "fatalities",
            "peak_hour_bucket",
            "visibility_km",
            "heavy_vehicle_share_pct",
            "traffic_congestion_index",
            "primary_cause",
        ]
    ].copy()

    # Export Power BI star-schema CSVs
    zones_df.to_csv(processed_dir / "dim_zone.csv", index=False)
    dim_date.to_csv(processed_dir / "dim_date.csv", index=False)
    fact_aqi.to_csv(processed_dir / "fact_aqi_daily.csv", index=False)
    fact_acc.to_csv(processed_dir / "fact_accidents_daily.csv", index=False)

    # Write SQLite database
    if db_path.exists():
        db_path.unlink()
    with sqlite3.connect(db_path) as conn:
        zones_df.to_sql("dim_zone", conn, index=False, if_exists="replace")
        dim_date.to_sql("dim_date", conn, index=False, if_exists="replace")
        fact_aqi.to_sql("fact_aqi_daily", conn, index=False, if_exists="replace")
        fact_acc.to_sql("fact_accidents_daily", conn, index=False, if_exists="replace")
        conn.execute("CREATE INDEX idx_aqi_zone_date ON fact_aqi_daily(zone_id, date_key)")
        conn.execute("CREATE INDEX idx_acc_zone_date ON fact_accidents_daily(zone_id, date_key)")

    return {
        "dim_zone_rows": len(zones_df),
        "dim_date_rows": len(dim_date),
        "fact_aqi_rows": len(fact_aqi),
        "fact_accidents_rows": len(fact_acc),
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    counts = run_etl(root)
    print("ETL complete:", counts)
