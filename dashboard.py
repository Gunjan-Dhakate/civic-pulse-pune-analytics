"""Interactive Streamlit BI Dashboard for Civic Pulse (Pune AQI & Road Safety)."""

import json
import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "civic_pulse.db"
METRICS = json.loads((ROOT / "reports" / "summary_metrics.json").read_text(encoding="utf-8"))
MART = pd.read_csv(ROOT / "data" / "processed" / "mart_zone_risk.csv")

st.set_page_config(page_title="Civic Pulse — Pune BI Dashboard", layout="wide")
st.title("Civic Pulse — Pune Air Quality & Road Safety Analytics")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Days Analyzed", METRICS["total_days"])
c2.metric("Overall Avg AQI", METRICS["overall_avg_aqi"])
c3.metric("Total Accidents", METRICS["total_accidents"])
c4.metric("Top Dual-Hazard Zone", METRICS["top_risk_zone"])

st.info(
    f"Welch t-test (High AQI >150 vs Normal): {METRICS['high_aqi_mean_daily_accidents']} vs "
    f"{METRICS['normal_aqi_mean_daily_accidents']} daily accidents (t = {METRICS['welch_t_stat']}, p = {METRICS['welch_p_value']})."
)

selected_zones = st.multiselect("Filter Pune Zones", MART["zone_name"].tolist(), default=MART["zone_name"].tolist())
filtered = MART[MART["zone_name"].isin(selected_zones)]

st.subheader("Zone Dual-Hazard Risk Matrix")
st.dataframe(filtered, use_container_width=True)

col1, col2 = st.columns(2)
col1.image(str(ROOT / "reports" / "figures" / "dual_hazard_quadrant.png"), use_container_width=True)
col2.image(str(ROOT / "reports" / "figures" / "high_aqi_causes.png"), use_container_width=True)
st.image(str(ROOT / "reports" / "figures" / "monthly_trends_top4.png"), use_container_width=True)

with sqlite3.connect(DB_PATH) as conn:
    daily = pd.read_sql_query(
        """
        SELECT a.date_key, z.zone_name, a.aqi, acc.accidents_count
        FROM fact_aqi_daily a
        JOIN fact_accidents_daily acc ON a.zone_id = acc.zone_id AND a.date_key = acc.date_key
        JOIN dim_zone z ON a.zone_id = z.zone_id
        """,
        conn,
    )
st.subheader("Daily Avg AQI Across Pune")
st.line_chart(daily.groupby("date_key")["aqi"].mean())
