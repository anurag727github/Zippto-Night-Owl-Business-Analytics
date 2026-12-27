# Architecture & Data Flow

## 1. Architecture overview
A batch analytics application with no backend REST API or authentication layer:

```text
Source ZIP / extracted CSV + JSON (unavailable in current bundle)
             |
             v
      src/analyze.py
             |
    validate + normalize + clean
             |
       pandas / NumPy / SciPy
             |
             v
      data/processed/*.csv + summary.json
         |                |
         v                v
      app.py     zippto_analysis.sqlite
 (Streamlit + Plotly)     |
                          v
                 sql/analysis_queries.sql
```

## 2. Expected source inputs (for `src/analyze.py`)
- `orders.csv`
- `customers.csv`
- `experiment_assignment.csv`
- `stores.csv`
- `riders.csv`
- `cost_rider_by_hour.csv`
- `cost_sheet.json`

## 3. Main modules
- `src/analyze.py`
  - `read_dataset`: extracts ZIP (to `zippto_raw/`) or reads an extracted directory.
  - `welch`: computes Welch two-sample difference, 95% CI, and p-value.
  - `run(data_path, out_dir)`: normalizes UTC-to-IST timestamps, validates city aliases, fails on conflicting duplicate timestamps / orphan `-R` refunds / missing rider-hour costs, links refunds, computes vectorized `store_cost_alloc`, runs experiment tests, and writes outputs to `out_dir`.
- `app.py`
  - Loads `data/processed/` via `@st.cache_data`.
  - Dynamic filters (`City`, `Hour band`, `Week`, `Experiment group`) update all KPIs, charts (`Net GMV by city`, `Orders by IST hour`, `Contribution margin per order`, `Weekly night orders per assigned user`), and the 500-row order drill-down.
  - Preserves full assigned-user denominators from `experiment_user_metrics.csv`.
  - Exports all filtered rows via `st.download_button` (`zippto_filtered_orders.csv`).
- `sql/analysis_queries.sql`
  - 12 SQLite queries matching the 12 business questions. Q1–Q9 and Q12 run against `zippto_analysis.sqlite`; Q10 and Q11 are commented out pending `raw_orders`.
- `tests/test_project.py`
  - Automated `unittest` suite covering pipeline validations, SQLite query execution/reconciliation, cross-artifact consistency, and dashboard `AppTest` smoke/filter checks.

## 4. Processed outputs (`data/processed/`)
- `clean_delivered_orders.csv` (316,981 rows)
- `since_launch_orders.csv` (173,726 rows)
- `data_quality_checks.csv` (6 rows)
- `net_gmv_by_city.csv` (4 rows)
- `night_cm_by_city.csv` (4 rows)
- `experiment_weekly.csv` (16 rows)
- `experiment_user_metrics.csv` (42,000 rows)
- `12_answers_with_queries.csv` (12 rows)
- `summary.json`

## 5. SQLite database (`zippto_analysis.sqlite`)
Loaded from `data/processed/*.csv` (no raw tables fabricated):
- `clean_delivered_orders`
- `since_launch_orders`
- `data_quality_checks`
- `net_gmv_by_city`
- `night_cm_by_city`
- `experiment_weekly`
- `experiment_user_metrics`
- `answers_with_queries`

## 6. Key transformation rules
- Trailing `Z` = UTC converted to IST (`Asia/Kolkata`); naive timestamps = IST.
- Night window: IST hour `00:00–03:59` (`hour BETWEEN 0 AND 3`).
- Launch date: `2026-09-28 00:00:00` IST.
- Revenue: `gross_margin_on_goods × (GMV + refund_gmv − discount) + delivery_fee`.
- Variable cost: hourly rider cost + packaging cost per order.
- Night fixed store cost: `₹2,300` per night-enabled store per calendar night (16 stores × 56 nights = `₹2,060,800`; 0 empty store-nights in processed outputs), allocated proportionally across night orders only; Day orders incur `₹0`.
- Experiment denominator: all 42,000 assigned users, including zero-order users.
