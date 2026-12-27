# Implementation Plan / Agent Task List

## P0 — Environment & Baseline Verification
- [x] Create `.venv` with Python 3.11.9 and install `requirements.txt`.
- [x] Verify existing `app.py` launches without exceptions.

## P1 — Dashboard Fixes (`app.py`)
- [x] Make all charts, KPIs, and weekly experiment readout respond to active filters.
- [x] Preserve full assigned-user denominators and existing contribution-margin logic.
- [x] Add filtered CSV download button (`zippto_filtered_orders.csv`).
- [x] Surface fixed-cost allocation and causal/conversion caveats; handle empty slices safely.

## P2 — SQLite Export & SQL Reconciliation
- [x] Build `zippto_analysis.sqlite` from existing `data/processed/*.csv` (8 tables).
- [x] Convert `sql/analysis_queries.sql` to valid SQLite syntax.
- [x] Verify Q1–Q9 and Q12 reconcile against `summary.json` and `12_answers_with_queries.csv`.
- [x] Clearly mark Q10 and Q11 as blocked on missing `raw_orders`.

## P3 — Pipeline Hardening (`src/analyze.py`)
- [x] Add hard-fail validation for conflicting timestamps on duplicate `order_id`s.
- [x] Add hard-fail validation for orphan `-R` refund rows.
- [x] Add hard-fail validation for missing hourly rider costs.
- [x] Vectorize `store_cost_alloc` with pandas/NumPy.
- [x] Verify validations and allocation with focused synthetic unit tests.

## P4 — Final Tests & Documentation Alignment
- [x] Add automated test suite `tests/test_project.py`.
- [x] Align `README.md`, `STACK.md`, `ARCHITECTURE.md`, `TESTS.md`, and `TASKS.md` with actual implementation.
- [x] Verify cross-artifact consistency and document raw-dataset limitation.

## Blocked Item
- [ ] Full end-to-end rerun of `src/analyze.py` and execution of Q10/Q11 on `raw_orders` (requires unavailable `zippto_night_owl_v1.1.zip`).
