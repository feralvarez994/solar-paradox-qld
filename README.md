# ☀️ Solar Paradox QLD

**How rooftop solar reshaped Queensland's electricity market, and whether a home battery pays off.**

Queensland has one of the highest rooftop solar uptakes in the world. At midday there is so much
solar that wholesale prices often drop to zero or below; at sunset everyone switches on the air-con
and prices spike. This is the famous *duck curve*.

This project builds an end-to-end data platform on public AEMO data to answer:

1. How has Queensland's daily price curve changed since 2019?
2. How often is electricity free (or negatively priced), and when?
3. What is solar energy exported at midday really worth?
4. **Would a home battery pay for itself** if it stored midday solar for the evening peak?

## Architecture

```mermaid
flowchart LR
    A[AEMO NEMweb<br/>5-min price & demand] -->|Python ingest<br/>local / GitHub Actions| B[Unity Catalog Volume<br/>raw CSV]
    B -->|Auto Loader| C[(Bronze<br/>Delta)]
    C -->|PySpark + DQ checks| D[(Silver<br/>Delta)]
    D -->|dbt models| E[(Gold<br/>Delta)]
    E --> F[Databricks Dashboard]
    E --> G[Battery simulator app]
    E --> H[LLM Q&A layer]
```

**Why download outside Databricks?** Databricks Free Edition restricts outbound internet access,
so ingestion runs in Python (locally or on a GitHub Actions schedule) and pushes files into a
Unity Catalog Volume. It also mirrors a common real-world pattern: a landing zone decoupled from processing.

## Tech stack

| Layer | Technology |
|---|---|
| Ingestion | Python, `requests`, Databricks SDK |
| Storage | Unity Catalog Volumes, Delta Lake |
| Processing | Databricks (serverless), PySpark, Auto Loader |
| Modelling | dbt *(phase 2)* |
| Orchestration | Databricks Jobs, Asset Bundles, GitHub Actions *(phase 2)* |
| Quality | Pytest, Ruff, in-pipeline data quality checks |
| CI/CD | GitHub Actions |
| Serving | Databricks Dashboards, Databricks Apps, LLM *(phase 3)* |

## Repository layout

```
├── src/solar_paradox/ingest/     # Python package: download + upload raw files
├── databricks/notebooks/         # 00 setup · 01 bronze · 02 silver
├── tests/                        # Unit tests (no network needed)
└── .github/workflows/ci.yml      # Lint + tests on every push
```

## Data

- **Source:** [AEMO Aggregated price and demand data](https://aemo.com.au/energy-systems/electricity/national-electricity-market-nem/data-nem/aggregated-data)
- **Grain:** one row per NEM region per settlement interval (30 min until Sep 2021, 5 min from Oct 2021)
- **Time zone:** NEM market time (AEST, UTC+10, no daylight saving), the same as Queensland local time
- `SETTLEMENTDATE` marks the **end** of each interval

## Getting started

```bash
# 1. Install
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 2. Run tests
pytest

# 3. Download Queensland data, Jan 2019 → last full month
python -m solar_paradox.ingest.aemo_price_demand --start 2019-01 --regions QLD1

# 4. In Databricks, run databricks/notebooks/00_setup.py once

# 5. Upload raw files to the Volume
export DATABRICKS_HOST=https://<your-workspace>.cloud.databricks.com
export DATABRICKS_TOKEN=<personal-access-token>
python -m solar_paradox.ingest.upload_to_volume

# 6. Run 01_bronze then 02_silver in Databricks
```

## Roadmap

- [x] **Phase 1 – Foundation:** ingestion package, tests, CI, bronze & silver layers
- [ ] **Phase 2 – Modelling & orchestration:** dbt gold models (duck curve, negative-price stats),
      Databricks Job via Asset Bundles, scheduled GitHub Actions ingestion
- [ ] **Phase 3 – Serving:** dashboard, battery-payback simulator (Databricks App), LLM Q&A over gold tables
- [ ] **Phase 4 – Enrichment:** rooftop PV generation data, weather (BoM)

## Author

Fernando: commercial & data analyst moving into data engineering, based on the Sunshine Coast, QLD.
