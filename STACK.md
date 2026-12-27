# Tech Stack & Local Setup

## 1. Runtime and libraries
- **Language:** Python 3.11 (verified with Python 3.11.9).
- **Data processing:** `pandas`, `numpy`.
- **Statistics:** `scipy` (`scipy.stats`).
- **Dashboard:** `streamlit`, `plotly`.
- **Query store:** SQLite via Python standard-library `sqlite3`.
- **Tests:** Python standard-library `unittest` + `streamlit.testing.v1.AppTest`.

## 2. Dependencies (`requirements.txt`)
```text
pandas>=2.0
numpy>=1.24
scipy>=1.10
streamlit>=1.30
plotly>=5.18
```

## 3. Windows PowerShell setup
```powershell
# From project root
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```
*(If `uv` is available, `uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt` also works.)*

## 4. Run the pipeline (requires raw dataset)
```powershell
.\.venv\Scripts\python.exe src/analyze.py --data "path\to\zippto_night_owl_v1.1.zip" --out data/processed
```
*(The raw dataset is currently unavailable in this bundle; existing outputs are already present in `data/processed/`.)*

## 5. Run the dashboard
`app.py` reads the generated CSVs and `summary.json` from `data/processed/`:
```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

## 6. SQLite database & SQL queries
- Database: `zippto_analysis.sqlite` (8 tables built from `data/processed/*.csv`).
- Queries: `sql/analysis_queries.sql` (SQLite syntax; Q1–Q9 and Q12 executable; Q10–Q11 require `raw_orders`).

## 7. Validation commands
```powershell
.\.venv\Scripts\python.exe -m compileall src app.py
.\.venv\Scripts\python.exe -m unittest tests/test_project.py -v
```
