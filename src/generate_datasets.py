"""Generate realistic Pune CPCB-style AQI and data.gov.in-style road accident datasets."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PuneZoneProfile:
    zone_id: int
    zone_name: str
    corridor_type: str
    population_density_band: str
    road_length_km: float
    cpcb_station_code: str
    road_corridor: str
    junction_type: str
    base_pm25: float
    heavy_vehicle_pct: float
    congestion_base: float
    accident_rate_base: float


PUNE_ZONES: list[PuneZoneProfile] = [
    PuneZoneProfile(1, "Hadapsar", "Industrial + Highway Transit", "High", 18.5, "CPCB-PNQ-HAD", "Pune-Solapur Hwy (NH-65)", "Multi-leg Signalized", 78.0, 34.0, 8.6, 2.35),
    PuneZoneProfile(2, "Katraj", "Highway Bottleneck + Ghat Approach", "High", 14.2, "CPCB-PNQ-KAT", "Satara Rd / Katraj Bypass", "Grade-Separated + Chokepoint", 74.0, 38.0, 8.4, 2.20),
    PuneZoneProfile(3, "Bhosari (PCMC)", "MIDC Industrial Belt", "High", 16.0, "CPCB-PNQ-BHO", "Pune-Nashik Hwy (NH-60)", "Industrial Intersection", 82.0, 41.0, 8.1, 2.05),
    PuneZoneProfile(4, "Shivajinagar", "Urban Commercial Core", "Very High", 15.8, "CPCB-PNQ-SHV", "JM Rd / University Chowk", "Rotary + Bus Corridor", 63.0, 14.0, 8.8, 1.55),
    PuneZoneProfile(5, "Alandi Road", "Peri-Urban Transit + Construction", "Medium-High", 13.5, "CPCB-PNQ-ALN", "Alandi-Vishrantwadi Rd", "Unsignalized Arterial", 68.0, 27.0, 7.2, 1.65),
    PuneZoneProfile(6, "Karve Road", "Dense Commuter Corridor", "Very High", 12.4, "CPCB-PNQ-KRV", "Karve Rd / Nal Stop", "Metro-Impacted Signal", 60.0, 11.0, 8.3, 1.40),
    PuneZoneProfile(7, "Hinjewadi", "IT Park Expressway", "High", 19.0, "CPCB-PNQ-HNJ", "Wakad-Hinjewadi Phase 1-3", "Expressway Ramp", 58.0, 22.0, 8.5, 1.70),
    PuneZoneProfile(8, "Lohegaon", "Airport + Outer Ring Growth", "Medium", 16.4, "CPCB-PNQ-LOH", "Dhanori-Lohegaon Airport Rd", "Two-Way Arterial", 54.0, 19.0, 6.7, 1.15),
    PuneZoneProfile(9, "Yerwada", "Mixed Residential + Arterial", "High", 14.8, "CPCB-PNQ-YER", "Nagar Rd / Golf Course Chowk", "Multi-lane Signal", 57.0, 18.0, 7.6, 1.35),
    PuneZoneProfile(10, "Kothrud (Paud Rd)", "Residential + Institutional", "High", 13.0, "CPCB-PNQ-KTH", "Paud Rd / Chandni Chowk", "Flyover Merge", 49.0, 15.0, 7.1, 1.10),
]


def _classify_aqi(aqi: int) -> str:
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Satisfactory"
    if aqi <= 200:
        return "Moderate"
    if aqi <= 300:
        return "Poor"
    return "Very Poor"


def _season_for_month(month: int) -> str:
    if month in (6, 7, 8, 9):
        return "Monsoon"
    if month in (10, 11, 12, 1, 2):
        return "Winter"
    return "Summer"


def generate_raw_datasets(output_dir: Path, seed: int = 42) -> tuple[Path, Path, Path]:
    """Generate zone metadata, daily CPCB-format AQI records, and daily accident records."""
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 210 days spanning Monsoon -> Post-Monsoon -> Early Winter (May 2026 - Nov 2026)
    dates = pd.date_range("2026-05-01", "2026-11-26", freq="D")

    zones_df = pd.DataFrame(
        [
            {
                "zone_id": z.zone_id,
                "zone_name": z.zone_name,
                "corridor_type": z.corridor_type,
                "population_density_band": z.population_density_band,
                "road_length_km": z.road_length_km,
                "cpcb_station_code": z.cpcb_station_code,
            }
            for z in PUNE_ZONES
        ]
    )

    aqi_rows: list[dict] = []
    accident_rows: list[dict] = []

    causes_industrial = ["Heavy Vehicle Blindspot", "Low Visibility Haze", "Overspeeding", "Lane Merge Conflict"]
    causes_urban = ["Signal Violation", "Congestion Rear-End", "Two-Wheeler Skid", "Pedestrian Crossing"]

    for dt in dates:
        month = dt.month
        season = _season_for_month(month)
        is_weekend = dt.dayofweek >= 5

        # Seasonal pollution multiplier (monsoon washes particulates; winter inversion traps PM2.5)
        if season == "Monsoon":
            season_pm_factor = 0.62
            weather = "Rainy" if rng.random() < 0.6 else "Cloudy"
        elif season == "Winter":
            season_pm_factor = 1.48
            weather = "Hazy" if rng.random() < 0.65 else "Clear"
        else:
            season_pm_factor = 1.05
            weather = "Clear" if rng.random() < 0.75 else "Dusty"

        weekend_traffic_factor = 0.86 if is_weekend else 1.06

        for z in PUNE_ZONES:
            pm25 = max(14.0, z.base_pm25 * season_pm_factor * weekend_traffic_factor + rng.normal(0, 9.5))
            pm10 = max(pm25 * 1.45, pm25 * rng.uniform(1.55, 1.95) + rng.normal(0, 12.0))
            no2 = max(12.0, (24.0 + 0.55 * z.heavy_vehicle_pct) * weekend_traffic_factor + rng.normal(0, 5.5))
            so2 = max(4.0, (9.0 + 0.25 * z.heavy_vehicle_pct) + rng.normal(0, 2.5))
            co = max(0.3, round(0.75 + 0.012 * pm25 + rng.normal(0, 0.15), 3))

            # Indian NAQI sub-index approximation dominated by PM2.5 / PM10
            sub_pm25 = (pm25 / 60.0) * 100.0 if pm25 <= 60 else 100.0 + ((pm25 - 60.0) / 30.0) * 100.0
            sub_pm10 = (pm10 / 100.0) * 100.0 if pm10 <= 100 else 100.0 + ((pm10 - 100.0) / 150.0) * 100.0
            aqi = int(np.clip(round(max(sub_pm25, sub_pm10) + rng.normal(0, 6.0)), 28, 390))

            aqi_rows.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "zone": z.zone_name,
                    "station_id": z.cpcb_station_code,
                    "pm25": round(pm25, 2),
                    "pm10": round(pm10, 2),
                    "no2": round(no2, 2),
                    "so2": round(so2, 2),
                    "co": round(co, 3),
                    "aqi": aqi,
                    "aqi_category": _classify_aqi(aqi),
                    "weather_condition": weather,
                }
            )

            # Visibility drops with higher PM2.5 and monsoon rain
            rain_penalty = 1.8 if weather == "Rainy" else 0.0
            visibility_km = round(float(np.clip(9.2 - 0.032 * pm25 - rain_penalty + rng.normal(0, 0.55), 1.1, 10.0)), 2)
            heavy_share = round(float(np.clip(z.heavy_vehicle_pct + rng.normal(0, 3.2), 5.0, 55.0)), 2)
            congestion = round(float(np.clip(z.congestion_base * weekend_traffic_factor + rng.normal(0, 0.5), 2.5, 10.0)), 2)

            # Accident rate increases with heavy vehicle share, congestion, low visibility, and high AQI haze
            haze_risk = 0.0048 * max(0, aqi - 110)
            vis_risk = 0.22 * max(0.0, 5.5 - visibility_km)
            rain_risk = 0.35 if weather == "Rainy" else 0.0
            expected_accidents = max(0.25, z.accident_rate_base * weekend_traffic_factor + haze_risk + vis_risk + rain_risk)
            accidents_count = int(rng.poisson(expected_accidents))

            severe_injuries = int(rng.binomial(accidents_count, 0.32 if heavy_share > 25 else 0.20)) if accidents_count > 0 else 0
            fatalities = int(rng.binomial(severe_injuries, 0.16 if heavy_share > 30 else 0.08)) if severe_injuries > 0 else 0

            peak_bucket = rng.choice(
                ["08:00-11:00 Morning Peak", "18:00-21:00 Evening Peak", "22:00-02:00 Freight Night", "12:00-17:00 Midday"],
                p=[0.32, 0.38, 0.18 if heavy_share > 25 else 0.08, 0.12 if heavy_share > 25 else 0.22],
            )
            cause_pool = causes_industrial if heavy_share > 25 else causes_urban
            cause_probs = [0.28, 0.32, 0.22, 0.18] if visibility_km < 4.5 else [0.30, 0.18, 0.28, 0.24]
            primary_cause = rng.choice(cause_pool, p=cause_probs)

            accident_rows.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "zone": z.zone_name,
                    "road_corridor": z.road_corridor,
                    "junction_type": z.junction_type,
                    "accidents_count": accidents_count,
                    "severe_injuries": severe_injuries,
                    "fatalities": fatalities,
                    "peak_hour_bucket": peak_bucket,
                    "visibility_km": visibility_km,
                    "heavy_vehicle_share_pct": heavy_share,
                    "traffic_congestion_index": congestion,
                    "primary_cause": primary_cause,
                }
            )

    zones_path = output_dir / "pune_zones_reference.csv"
    aqi_path = output_dir / "pune_aqi_daily.csv"
    accidents_path = output_dir / "pune_road_accidents.csv"

    zones_df.to_csv(zones_path, index=False)
    pd.DataFrame(aqi_rows).to_csv(aqi_path, index=False)
    pd.DataFrame(accident_rows).to_csv(accidents_path, index=False)
    return zones_path, aqi_path, accidents_path


if __name__ == "__main__":
    base = Path(__file__).resolve().parents[1] / "data" / "raw"
    z_p, a_p, acc_p = generate_raw_datasets(base)
    print(f"Generated raw datasets:\n- {z_p}\n- {a_p}\n- {acc_p}")
