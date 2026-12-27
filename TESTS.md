# Acceptance Tests & Pass/Fail Checks

Run tests with:
```powershell
.\.venv\Scripts\python.exe -m unittest tests/test_project.py -v
```

## A. Input and data-quality checks
- [ ] **A1 — Input contract (raw rerun blocked):** `src/analyze.py` reads ZIP or directory; full rerun blocked by unavailable raw dataset.
- [ ] **A2 — Raw preservation (raw rerun blocked):** raw row counts recorded in `data_quality_checks.csv` / `summary.json`.
- [x] **A3 — Duplicate IDs / timestamp conflicts:** code-level test verifies `ValueError` on conflicting normalized timestamps across duplicate `order_id`s.
- [x] **A4 — City aliases:** `src/analyze.py` maps supported aliases and raises `ValueError` on unmapped cities (tested with `blr` alias).
- [x] **A5 — Timestamp semantics:** trailing `Z` converts UTC → IST; naive stays IST (verified via unit test `2026-09-28T19:30:00Z` → `2026-09-29 01:00` IST).
- [x] **A6 — Night boundary:** IST hour `00:00–03:59` classified as night.
- [x] **A7 — Test orders:** `is_test` excluded from `delivered` and `refunds`.
- [x] **A8 — Orphan refund check:** code-level test verifies `ValueError` on orphan `-R` refund rows.
- [x] **A9 — Rider cost coverage:** code-level test verifies `ValueError` on missing hourly rider cost.

## B. Business metric checks (`sql/analysis_queries.sql` vs `zippto_analysis.sqlite`)
- [x] **B1–B9, B12:** Verified via `unittest` against `summary.json` and `12_answers_with_queries.csv`.
- [ ] **B10–B11 (Q10, Q11):** Blocked — require `raw_orders` table from unavailable raw dataset. Reference counts exist in `data_quality_checks.csv`.

## C. Unit economics checks
- [x] **C1–C5:** Formula and vectorized `store_cost_alloc` verified via synthetic fixture unit test (`O1=1150`, `O2=1150`, `O3=0`, `O4=2300`).
- [x] **C6:** `store_cost_alloc.sum()` across `since_launch_orders` equals `2,060,800.0` (`night_store_cost_total`; 0 empty store-nights).

## D. Experiment checks
- [x] **D1–D5:** `experiment_user_metrics` contains all `42,000` assigned users; dashboard labels proportional fixed-cost allocation and non-session conversion caveats.

## E. Dashboard checks (`app.py` via `AppTest`)
- [x] **E1–E3, E5–E7:** Startup, default & combined filter checks (`Hyderabad + Night`, `Hyderabad + Day + free_delivery`), CSV download button, fixed-cost notes verified with 0 exceptions and 0 deprecation warnings.
- [x] **E4 — Empty slice:** Handled defensively in `app.py` (`—` / `₹0` KPIs, `st.info` fallback, disabled download button).

## F. Handoff checks
- [x] **F1 — Environment:** `.venv` (Python 3.11.9) installed cleanly from `requirements.txt`.
- [ ] **F1b — Raw pipeline rerun:** Unverified — raw dataset unavailable.
- [x] **F2 — SQL:** All 10 supported queries (Q1–Q9, Q12) execute and reconcile in `zippto_analysis.sqlite`.
- [x] **F3 — Documentation:** Aligned with actual file paths and commands.
- [x] **F4 — Safety:** No secrets or raw customer files committed.

## Baseline Reference Snapshot
Processed outputs (`data/processed/summary.json`, `12_answers_with_queries.csv`, `reports/analysis_report.md`, and `zippto_analysis.sqlite`) consistently record:
- `316,981` clean delivered orders
- `3,702` duplicate rows removed *(from original run)*
- `102,224` raw UTC-stamped rows *(from original run)*
- `16.89%` night share (`29,343 / 173,726`)
- Night AOV `₹475.08` vs Day `₹575.30`
- Night/Day on-time `80.31%` / `66.58%`
- Night/Day contribution **`−₹24.36` / `₹94.88`** per order *(Note: an earlier spec draft cited `−₹25.62`; all generated artifacts consistently show `−₹24.36`.)*
- Weakest night city: Hyderabad (`−₹54.67`/order)
- Night/Day refund rate `2.72%` / `1.81%`
- Experiment lift: `14.85%` (`0.7467` vs `0.6501` night orders/assigned user)
