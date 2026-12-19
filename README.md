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
| Modelling | dbt Core + dbt-databricks (SQL warehouse) |
| Orchestration | Databricks Jobs, Asset Bundles, GitHub Actions *(phase 2)* |
| Quality | Pytest, Ruff, in-pipeline data quality checks |
| CI/CD | GitHub Actions |
| Serving | Databricks Dashboards, Databricks Apps, LLM *(phase 3)* |

## Repository layout

```
├── src/solar_paradox/ingest/     # Python package: download + upload raw files
├── databricks/notebooks/         # 00 setup · 01 bronze · 02 silver
├── dbt/                          # Gold layer: staging → intermediate → gold models + tests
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

# 7. Build the gold layer with dbt (needs a SQL warehouse HTTP path)
pip install -e ".[dbt]"
export DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/<warehouse-id>
dbt build --project-dir dbt --profiles-dir dbt
```

## Gold layer (dbt)

```
silver_price_demand ─> stg_price_demand ─> int_price_demand_30min ─┬─> gold_duck_curve
                              │                                     ├─> gold_price_monthly
                              └─────────────────────────────────────┴─> gold_price_yearly
```

| Model | Grain | Answers |
|---|---|---|
| `gold_price_yearly` | region × year | Average price and share of time at zero/negative prices |
| `gold_duck_curve` | region × year × hour | How the daily price curve changed since 2019 |
| `gold_price_monthly` | region × month | Trend, plus the evening-minus-midday spread a battery could capture |

Two modelling decisions worth knowing:

- **Weight by time, not rows.** 2021 mixes 30-minute rows (Jan–Sep) and 5-minute rows (Oct–Dec).
  A plain `avg()` over-weights the last quarter, so every average is weighted by `interval_minutes`.
- **5 minutes is the reference; 30 minutes is only for history.** Since Oct 2021 the official
  price is the 5-minute price, so `max_price_5min` / `min_price_5min` are the extremes to quote.
  2019–Sep 2021 only has 30-minute prices (each the average of six 5-minute prices, which were not
  published), so `int_price_demand_30min` rolls every interval up to 30 minutes for long-run
  comparisons back to 2019. Averages and free/negative time always use the original intervals.

## Roadmap

- [x] **Phase 1 – Foundation:** ingestion package, tests, CI, bronze & silver layers
- [x] **Phase 2a – Gold layer:** dbt models (duck curve, yearly and monthly price stats) with tests
- [ ] **Phase 2b – Orchestration:** Databricks Job via Asset Bundles, scheduled GitHub Actions ingestion
- [ ] **Phase 3 – Serving:** dashboard, battery-payback simulator (Databricks App), LLM Q&A over gold tables
- [ ] **Phase 4 – Enrichment:** rooftop PV generation data, weather (BoM)

## Author

Fernando: commercial & data analyst moving into data engineering, based on the Sunshine Coast, QLD.
