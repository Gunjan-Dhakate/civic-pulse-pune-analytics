-- PostgreSQL Star Schema for Civic Pulse (Pune AQI + Road Safety)

CREATE TABLE IF NOT EXISTS dim_zone (
    zone_id INTEGER PRIMARY KEY,
    zone_name VARCHAR(100) NOT NULL UNIQUE,
    corridor_type VARCHAR(60) NOT NULL,
    population_density_band VARCHAR(30) NOT NULL,
    road_length_km NUMERIC(6, 2) NOT NULL,
    cpcb_station_code VARCHAR(40) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key DATE PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    day_of_week VARCHAR(15) NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    season VARCHAR(20) NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_aqi_daily (
    aqi_record_id SERIAL PRIMARY KEY,
    date_key DATE NOT NULL REFERENCES dim_date(date_key),
    zone_id INTEGER NOT NULL REFERENCES dim_zone(zone_id),
    pm25 NUMERIC(7, 2) NOT NULL,
    pm10 NUMERIC(7, 2) NOT NULL,
    no2 NUMERIC(7, 2) NOT NULL,
    so2 NUMERIC(7, 2) NOT NULL,
    co NUMERIC(6, 3) NOT NULL,
    aqi INTEGER NOT NULL,
    aqi_category VARCHAR(30) NOT NULL,
    weather_condition VARCHAR(30) NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_accidents_daily (
    accident_record_id SERIAL PRIMARY KEY,
    date_key DATE NOT NULL REFERENCES dim_date(date_key),
    zone_id INTEGER NOT NULL REFERENCES dim_zone(zone_id),
    road_corridor VARCHAR(120) NOT NULL,
    junction_type VARCHAR(60) NOT NULL,
    accidents_count INTEGER NOT NULL,
    severe_injuries INTEGER NOT NULL,
    fatalities INTEGER NOT NULL,
    peak_hour_bucket VARCHAR(30) NOT NULL,
    visibility_km NUMERIC(5, 2) NOT NULL,
    heavy_vehicle_share_pct NUMERIC(5, 2) NOT NULL,
    traffic_congestion_index NUMERIC(5, 2) NOT NULL,
    primary_cause VARCHAR(60) NOT NULL
);
