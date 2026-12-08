-- Civic Pulse Analytical SQL Queries (SQLite & PostgreSQL compatible)

-- 1. Combined Zone Risk Matrix: Which Pune zones have BOTH high AQI and high accident density?
WITH zone_metrics AS (
    SELECT
        z.zone_id,
        z.zone_name,
        z.corridor_type,
        z.road_length_km,
        ROUND(AVG(a.aqi), 2) AS avg_aqi,
        ROUND(AVG(a.pm25), 2) AS avg_pm25,
        SUM(CASE WHEN a.aqi > 150 THEN 1 ELSE 0 END) AS high_aqi_days,
        SUM(acc.accidents_count) AS total_accidents,
        SUM(acc.severe_injuries) AS total_severe_injuries,
        SUM(acc.fatalities) AS total_fatalities,
        ROUND(CAST(SUM(acc.accidents_count) AS FLOAT) / z.road_length_km, 2) AS accidents_per_km,
        ROUND(AVG(acc.heavy_vehicle_share_pct), 2) AS avg_heavy_vehicle_pct,
        ROUND(AVG(acc.visibility_km), 2) AS avg_visibility_km
    FROM dim_zone z
    JOIN fact_aqi_daily a ON z.zone_id = a.zone_id
    JOIN fact_accidents_daily acc ON z.zone_id = acc.zone_id AND a.date_key = acc.date_key
    GROUP BY z.zone_id, z.zone_name, z.corridor_type, z.road_length_km
),
ranked AS (
    SELECT
        *,
        RANK() OVER (ORDER BY avg_aqi DESC) AS aqi_rank,
        RANK() OVER (ORDER BY accidents_per_km DESC) AS accident_density_rank,
        ROUND(
            (avg_aqi / (SELECT MAX(avg_aqi) FROM zone_metrics)) * 50.0
            + (accidents_per_km / (SELECT MAX(accidents_per_km) FROM zone_metrics)) * 50.0,
            2
        ) AS composite_risk_score
    FROM zone_metrics
)
SELECT
    zone_name,
    corridor_type,
    avg_aqi,
    avg_pm25,
    high_aqi_days,
    total_accidents,
    accidents_per_km,
    total_fatalities,
    avg_heavy_vehicle_pct,
    avg_visibility_km,
    aqi_rank,
    accident_density_rank,
    composite_risk_score
FROM ranked
ORDER BY composite_risk_score DESC;

-- 2. Monthly Seasonality + Month-over-Month AQI Trend using LAG()
WITH monthly_zone AS (
    SELECT
        strftime('%Y-%m', a.date_key) AS year_month,
        z.zone_name,
        ROUND(AVG(a.aqi), 2) AS monthly_avg_aqi,
        SUM(acc.accidents_count) AS monthly_accidents
    FROM fact_aqi_daily a
    JOIN dim_zone z ON a.zone_id = z.zone_id
    JOIN fact_accidents_daily acc ON a.zone_id = acc.zone_id AND a.date_key = acc.date_key
    GROUP BY strftime('%Y-%m', a.date_key), z.zone_name
)
SELECT
    year_month,
    zone_name,
    monthly_avg_aqi,
    LAG(monthly_avg_aqi) OVER (PARTITION BY zone_name ORDER BY year_month) AS prev_month_aqi,
    ROUND(
        monthly_avg_aqi - LAG(monthly_avg_aqi) OVER (PARTITION BY zone_name ORDER BY year_month),
        2
    ) AS mom_aqi_delta,
    monthly_accidents
FROM monthly_zone
ORDER BY year_month, monthly_avg_aqi DESC;

-- 3. Primary Cause & Peak Hour Breakdown in High-Risk Zones (AQI > 150)
SELECT
    z.zone_name,
    acc.primary_cause,
    acc.peak_hour_bucket,
    COUNT(*) AS incident_days,
    SUM(acc.accidents_count) AS accidents_sum,
    ROUND(AVG(a.aqi), 1) AS avg_aqi_during_incidents,
    ROUND(AVG(acc.visibility_km), 2) AS avg_visibility_km
FROM fact_accidents_daily acc
JOIN fact_aqi_daily a ON acc.zone_id = a.zone_id AND acc.date_key = a.date_key
JOIN dim_zone z ON acc.zone_id = z.zone_id
WHERE a.aqi > 150
GROUP BY z.zone_name, acc.primary_cause, acc.peak_hour_bucket
HAVING SUM(acc.accidents_count) >= 10
ORDER BY accidents_sum DESC;
