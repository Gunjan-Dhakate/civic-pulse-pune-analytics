# Power BI Star Schema & DAX Measures Guide — Civic Pulse

## Data Model Relationships
Import the processed CSVs from `data/processed/`:
- `dim_zone[zone_id]` (1) ──▶ (*) `fact_aqi_daily[zone_id]`
- `dim_zone[zone_id]` (1) ──▶ (*) `fact_accidents_daily[zone_id]`
- `dim_date[date_key]` (1) ──▶ (*) `fact_aqi_daily[date_key]`
- `dim_date[date_key]` (1) ──▶ (*) `fact_accidents_daily[date_key]`

## Core DAX Measures

```dax
Avg AQI = AVERAGE(fact_aqi_daily[aqi])

Avg PM2.5 = AVERAGE(fact_aqi_daily[pm25])

High AQI Days =
CALCULATE(
    COUNTROWS(fact_aqi_daily),
    fact_aqi_daily[aqi] > 150
)

Total Accidents = SUM(fact_accidents_daily[accidents_count])

Total Fatalities = SUM(fact_accidents_daily[fatalities])

Accident Density (Per Km) =
DIVIDE(
    [Total Accidents],
    SUM(dim_zone[road_length_km]),
    0
)

Dual Hazard Flag =
IF(
    [Avg AQI] >= 145 && [Accident Density (Per Km)] >= 15,
    "Critical Dual-Hazard Zone",
    IF([Avg AQI] >= 120 || [Accident Density (Per Km)] >= 12, "Elevated Watch", "Moderate")
)

MoM AQI Change =
VAR CurrentAQI = [Avg AQI]
VAR PrevAQI = CALCULATE([Avg AQI], DATEADD(dim_date[date_key], -1, MONTH))
RETURN
    CurrentAQI - PrevAQI
```
