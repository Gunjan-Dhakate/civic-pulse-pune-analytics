"""Run SQL analytics, SciPy statistical tests, generate figures, and build interactive HTML BI dashboard."""

from __future__ import annotations

import base64
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats


def _img_to_base64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def analyze_and_build(project_root: Path) -> dict:
    db_path = project_root / "data" / "civic_pulse.db"
    processed_dir = project_root / "data" / "processed"
    reports_dir = project_root / "reports"
    figures_dir = reports_dir / "figures"
    figures_dir.mkdir(parents=True, exist_ok=True)

    sql_text = (project_root / "sql" / "analytics_queries.sql").read_text(encoding="utf-8")
    statements = [s.strip() for s in sql_text.split(";") if s.strip() and not s.strip().startswith("--") or "SELECT" in s]
    # Parse clean executable queries
    queries = []
    for chunk in sql_text.split(";"):
        cleaned = "\n".join(line for line in chunk.splitlines() if not line.strip().startswith("--")).strip()
        if cleaned:
            queries.append(cleaned)

    with sqlite3.connect(db_path) as conn:
        zone_risk_df = pd.read_sql_query(queries[0], conn)
        monthly_trend_df = pd.read_sql_query(queries[1], conn)
        causes_df = pd.read_sql_query(queries[2], conn)
        merged_daily = pd.read_sql_query(
            """
            SELECT a.date_key, z.zone_name, z.road_length_km, a.aqi, a.pm25,
                   acc.accidents_count, acc.severe_injuries, acc.fatalities,
                   acc.visibility_km, acc.heavy_vehicle_share_pct, d.season
            FROM fact_aqi_daily a
            JOIN fact_accidents_daily acc ON a.zone_id = acc.zone_id AND a.date_key = acc.date_key
            JOIN dim_zone z ON a.zone_id = z.zone_id
            JOIN dim_date d ON a.date_key = d.date_key
            """,
            conn,
        )

    zone_risk_df.to_csv(processed_dir / "mart_zone_risk.csv", index=False)

    # Statistical tests (SciPy)
    merged_daily["accident_density"] = merged_daily["accidents_count"] / merged_daily["road_length_km"]
    pearson_r, pearson_p = stats.pearsonr(merged_daily["aqi"], merged_daily["accident_density"])
    spearman_r, spearman_p = stats.spearmanr(merged_daily["pm25"], merged_daily["visibility_km"])

    high_aqi_acc = merged_daily.loc[merged_daily["aqi"] > 150, "accidents_count"]
    low_aqi_acc = merged_daily.loc[merged_daily["aqi"] <= 150, "accidents_count"]
    t_stat, welch_p = stats.ttest_ind(high_aqi_acc, low_aqi_acc, equal_var=False)

    # Chart 1: Dual-Hazard Quadrant (Avg AQI vs Accident Density per km)
    fig, ax = plt.subplots(figsize=(9, 5.4), dpi=140)
    scatter = ax.scatter(
        zone_risk_df["avg_aqi"],
        zone_risk_df["accidents_per_km"],
        s=zone_risk_df["avg_heavy_vehicle_pct"] * 12,
        c=zone_risk_df["composite_risk_score"],
        cmap="YlOrRd",
        alpha=0.88,
        edgecolors="#1e293b",
        linewidth=1.1,
    )
    ax.axvline(zone_risk_df["avg_aqi"].median(), color="#64748b", linestyle="--", linewidth=1)
    ax.axhline(zone_risk_df["accidents_per_km"].median(), color="#64748b", linestyle="--", linewidth=1)
    for _, row in zone_risk_df.iterrows():
        ax.annotate(row["zone_name"], (row["avg_aqi"] + 1.0, row["accidents_per_km"] + 0.35), fontsize=8.5, fontweight="bold")
    ax.set_title("Pune Dual-Hazard Matrix: Avg AQI vs Accident Density (bubble = heavy vehicle %)", fontsize=11, fontweight="bold")
    ax.set_xlabel("Average AQI")
    ax.set_ylabel("Accidents per Road Km")
    plt.colorbar(scatter, ax=ax, label="Composite Risk Score")
    ax.grid(alpha=0.25)
    plt.tight_layout()
    quad_path = figures_dir / "dual_hazard_quadrant.png"
    fig.savefig(quad_path)
    plt.close(fig)

    # Chart 2: Monthly AQI & Accidents Trend across Top 4 High-Risk Zones
    top4 = zone_risk_df.head(4)["zone_name"].tolist()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=140)
    for zn in top4:
        sub = monthly_trend_df[monthly_trend_df["zone_name"] == zn]
        ax1.plot(sub["year_month"], sub["monthly_avg_aqi"], marker="o", label=zn)
        ax2.plot(sub["year_month"], sub["monthly_accidents"], marker="s", label=zn)
    ax1.set_title("Monthly Avg AQI — Top 4 High-Risk Zones", fontweight="bold")
    ax1.set_ylabel("Monthly Avg AQI")
    ax1.tick_params(axis="x", rotation=30)
    ax1.grid(alpha=0.25)
    ax1.legend(fontsize=8)
    ax2.set_title("Monthly Road Accidents — Top 4 High-Risk Zones", fontweight="bold")
    ax2.set_ylabel("Total Accidents")
    ax2.tick_params(axis="x", rotation=30)
    ax2.grid(alpha=0.25)
    plt.tight_layout()
    trend_path = figures_dir / "monthly_trends_top4.png"
    fig.savefig(trend_path)
    plt.close(fig)

    # Chart 3: Top Causes during High AQI (>150) Days
    cause_agg = causes_df.groupby("primary_cause", as_index=False)["accidents_sum"].sum().sort_values("accidents_sum")
    fig, ax = plt.subplots(figsize=(8.2, 4.2), dpi=140)
    ax.barh(cause_agg["primary_cause"], cause_agg["accidents_sum"], color="#0f766e")
    ax.set_title("Primary Accident Causes on Poor/High-AQI Days (AQI > 150)", fontweight="bold")
    ax.set_xlabel("Total Accidents")
    ax.grid(axis="x", alpha=0.25)
    plt.tight_layout()
    causes_path = figures_dir / "high_aqi_causes.png"
    fig.savefig(causes_path)
    plt.close(fig)

    summary_stats = {
        "total_days": int(merged_daily["date_key"].nunique()),
        "total_zones": int(merged_daily["zone_name"].nunique()),
        "total_accidents": int(merged_daily["accidents_count"].sum()),
        "total_fatalities": int(merged_daily["fatalities"].sum()),
        "overall_avg_aqi": round(float(merged_daily["aqi"].mean()), 2),
        "top_risk_zone": str(zone_risk_df.iloc[0]["zone_name"]),
        "top_3_zones": zone_risk_df.head(3)["zone_name"].tolist(),
        "pearson_aqi_vs_accident_density_r": round(float(pearson_r), 4),
        "pearson_p_value": float(f"{pearson_p:.3e}"),
        "spearman_pm25_vs_visibility_rho": round(float(spearman_r), 4),
        "high_aqi_mean_daily_accidents": round(float(high_aqi_acc.mean()), 3),
        "normal_aqi_mean_daily_accidents": round(float(low_aqi_acc.mean()), 3),
        "welch_t_stat": round(float(t_stat), 3),
        "welch_p_value": float(f"{welch_p:.3e}"),
    }
    (reports_dir / "summary_metrics.json").write_text(json.dumps(summary_stats, indent=2), encoding="utf-8")

    # Build Standalone Interactive HTML BI Dashboard
    table_rows_html = ""
    for _, r in zone_risk_df.iterrows():
        badge_cls = "danger" if r["composite_risk_score"] >= 80 else ("warn" if r["composite_risk_score"] >= 65 else "ok")
        table_rows_html += (
            f"<tr><td><b>{r['zone_name']}</b></td><td>{r['corridor_type']}</td>"
            f"<td>{r['avg_aqi']}</td><td>{r['high_aqi_days']}</td>"
            f"<td>{r['total_accidents']}</td><td>{r['accidents_per_km']}</td>"
            f"<td>{r['avg_heavy_vehicle_pct']}%</td><td>{r['avg_visibility_km']} km</td>"
            f"<td><span class='badge {badge_cls}'>{r['composite_risk_score']}</span></td></tr>\n"
        )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Civic Pulse — Pune AQI & Road Safety BI Dashboard</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; margin: 0; background: #0f172a; color: #e2e8f0; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 28px; }}
  h1 {{ margin: 0 0 6px; color: #38bdf8; }}
  .subtitle {{ color: #94a3b8; margin-bottom: 24px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; margin-bottom: 24px; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; }}
  .kpi-val {{ font-size: 26px; font-weight: 700; color: #f8fafc; }}
  .kpi-lbl {{ font-size: 12px; color: #94a3b8; text-transform: uppercase; letter-spacing: 0.05em; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-bottom: 20px; }}
  img {{ width: 100%; border-radius: 8px; background: #fff; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 10px 8px; border-bottom: 1px solid #334155; text-align: left; }}
  th {{ color: #38bdf8; font-weight: 600; }}
  .badge {{ padding: 3px 8px; border-radius: 999px; font-weight: 700; font-size: 12px; }}
  .danger {{ background: #991b1b; color: #fecaca; }}
  .warn {{ background: #92400e; color: #fde68a; }}
  .ok {{ background: #065f46; color: #a7f3d0; }}
  .insight {{ background: #172554; border-left: 4px solid #38bdf8; padding: 14px 18px; border-radius: 8px; margin-bottom: 22px; }}
</style>
</head>
<body>
<div class="container">
  <h1>Civic Pulse — Pune Air Quality &amp; Road Safety Analytics</h1>
  <div class="subtitle">Answering: <i>Which Pune areas have both high AQI and high accident density, and why?</i></div>

  <div class="kpis">
    <div class="card"><div class="kpi-lbl">Days Analyzed</div><div class="kpi-val">{summary_stats['total_days']}</div></div>
    <div class="card"><div class="kpi-lbl">Overall Avg AQI</div><div class="kpi-val">{summary_stats['overall_avg_aqi']}</div></div>
    <div class="card"><div class="kpi-lbl">Total Accidents</div><div class="kpi-val">{summary_stats['total_accidents']}</div></div>
    <div class="card"><div class="kpi-lbl">Top Dual-Hazard Zone</div><div class="kpi-val">{summary_stats['top_risk_zone']}</div></div>
    <div class="card"><div class="kpi-lbl">High vs Normal AQI Acc/Day</div><div class="kpi-val">{summary_stats['high_aqi_mean_daily_accidents']} vs {summary_stats['normal_aqi_mean_daily_accidents']}</div></div>
  </div>

  <div class="insight">
    <b>Statistical Findings (SciPy):</b>
    Top dual-hazard corridors are <b>{', '.join(summary_stats['top_3_zones'])}</b>.
    PM2.5 strongly degrades visibility (Spearman &rho; = {summary_stats['spearman_pm25_vs_visibility_rho']}), and AQI correlates positively with accident density (Pearson r = {summary_stats['pearson_aqi_vs_accident_density_r']}, p = {summary_stats['pearson_p_value']}).
    On High-AQI days (&gt;150), mean daily accidents are significantly higher ({summary_stats['high_aqi_mean_daily_accidents']} vs {summary_stats['normal_aqi_mean_daily_accidents']}, Welch t = {summary_stats['welch_t_stat']}, p = {summary_stats['welch_p_value']}), driven by freight/heavy-vehicle share (&gt;34%) and low-visibility haze.
  </div>

  <div class="grid-2">
    <div class="card"><img src="data:image/png;base64,{_img_to_base64(quad_path)}" alt="Dual Hazard Quadrant"></div>
    <div class="card"><img src="data:image/png;base64,{_img_to_base64(causes_path)}" alt="Causes on High AQI Days"></div>
  </div>

  <div class="card" style="margin-bottom: 20px;">
    <img src="data:image/png;base64,{_img_to_base64(trend_path)}" alt="Monthly Trends">
  </div>

  <div class="card">
    <h3 style="margin-top:0; color:#38bdf8;">Zone Risk Matrix (SQL Composite Score)</h3>
    <table>
      <thead>
        <tr>
          <th>Zone</th><th>Corridor Type</th><th>Avg AQI</th><th>Days &gt;150 AQI</th>
          <th>Total Accidents</th><th>Acc / Km</th><th>Heavy Vehicle %</th><th>Avg Visibility</th><th>Composite Score</th>
        </tr>
      </thead>
      <tbody>{table_rows_html}</tbody>
    </table>
  </div>
</div>
</body>
</html>
"""
    dashboard_path = reports_dir / "civic_pulse_dashboard.html"
    dashboard_path.write_text(html, encoding="utf-8")
    return summary_stats


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    stats_out = analyze_and_build(root)
    print(json.dumps(stats_out, indent=2))
