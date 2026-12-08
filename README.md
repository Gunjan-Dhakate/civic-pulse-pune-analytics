# Civic Pulse — Pune Air Quality & Road Safety Analytics

**Target Roles:** Data Analyst, BI Analyst, Business Analyst  
**Core Question:** *Which areas in Pune experience both high Air Quality Index (AQI) and high road-accident density, and what operational/environmental factors explain the overlap?*

## Architecture
```
CPCB AQI CSV + data.gov.in Road Accident CSV
        │
        ▼
Python ETL & Cleaning (Pandas) ──▶ SQLite / PostgreSQL Star Schema
        │                                  │
        ▼                                  ▼
Statistical Analysis (SciPy)      SQL Analytics (CTEs + Window Functions)
        │                                  │
        └──────────────┬───────────────────┘
                       ▼
     Power BI Star Exports + DAX Measures + Interactive HTML Dashboard
```

## Project Structure
- `src/generate_datasets.py`: Generates realistic Pune open-data structured CSVs aligned with CPCB AQI & data.gov.in accident schemas (or ingests real raw CSVs when present).
- `src/etl_pipeline.py`: Cleans, validates, loads `data/civic_pulse.db`, and exports Power BI star-schema CSVs to `data/processed/`.
- `src/analyze_and_build_dashboard.py`: Runs SQL analytics, SciPy hypothesis testing & correlation analysis, generates charts, and builds `reports/civic_pulse_dashboard.html`.
- `sql/schema_postgres.sql`: PostgreSQL-compatible star-schema DDL.
- `sql/analytics_queries.sql`: CTE + window-function analytical queries (`RANK()`, `AVG() OVER`, `LAG()`).
- `powerbi/dax_measures.md`: Ready-to-paste Power BI DAX measures & data-model setup guide.
- `tests/test_civic_pulse.py`: Automated pytest suite.

## Run End-to-End
```bash
pip install -r requirements.txt
python src/generate_datasets.py
python src/etl_pipeline.py
python src/analyze_and_build_dashboard.py
pytest
```
