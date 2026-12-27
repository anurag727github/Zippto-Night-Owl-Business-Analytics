# Zippto Night Owl — Analytics & Dashboard

Reproducible batch analytics pipeline, SQLite query store, and interactive Streamlit dashboard evaluating Zippto's late-night delivery operations (00:00–03:59 IST).

## Project Structure
- `src/analyze.py` — Cleaning, validation, unit economics, experiment analysis, and CSV/JSON export.
- `app.py` — Interactive Streamlit dashboard reading `data/processed/`.
- `data/processed/` — Pre-generated analytical CSVs and `summary.json`.
- `zippto_analysis.sqlite` — SQLite database populated from `data/processed/*.csv`.
- `sql/analysis_queries.sql` — 12 SQLite business-question queries (Q10–Q11 commented out; require raw `raw_orders`).
- `reports/` — Analysis report and CFO memo (Markdown + PDF).
- `tests/test_project.py` — Automated unit, SQLite, cross-artifact, and dashboard tests.
- `zippto_analysis.ipynb` — Exploratory/runner notebook.
- Specification docs: `PRD.md`, `STACK.md`, `ARCHITECTURE.md`, `RULES.md`, `TASKS.md`, `TESTS.md`.

## Quick Start (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run Dashboard
```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

## Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m unittest tests/test_project.py -v
```

## Re-run Pipeline (Requires Raw Dataset)
```powershell
.\.venv\Scripts\python.exe src/analyze.py --data <path-to-zip-or-dir> --out data/processed
```

> **Note on raw data availability:** The original raw dataset (`zippto_night_owl_v1.1.zip`) is **not** included in this bundle and is currently unavailable. Existing `data/processed/` outputs, `zippto_analysis.sqlite`, and `reports/` are preserved from the original run. Full end-to-end pipeline reproducibility and raw-table SQL queries (Q10, Q11) cannot be re-verified until the raw dataset is supplied.
