# Product Requirements — Zippto Night Owl

## 1. Product summary
Build a reproducible analytics application that answers whether Zippto's late-night delivery operation (00:00–03:59 India Standard Time) is operationally and financially sustainable. The product turns supplied order, customer, experiment, store, rider and cost files into a cleaned analytical dataset, business-question answers, an experiment readout and an interactive Streamlit dashboard.

This is an analytics/decision-support tool, not a customer-facing ordering app.

## 2. Users and decisions
- **CFO / Finance:** decide whether night operations and free-delivery incentives should scale.
- **Operations leaders:** identify city, store-night and rider-cost issues.
- **Product / Growth:** assess free-delivery experiment lift, repeat behaviour and possible novelty decay.
- **Data analysts:** reproduce cleaning, metrics and SQL answers.

## 3. Scope and business context
- Four cities: Bengaluru, Mumbai, Gurugram and Hyderabad.
- Night window: local IST hour 00:00 through 03:59; all other hours are Day.
- Launch cohort begins 28 September 2026; analyse the supplied 16-week period.
- Analyse delivered, non-test orders for core operating metrics. Preserve raw rows for data-quality counts and keep refunds as linked adjustment events.
- Compare experiment groups `free_delivery` and `control` using all assigned users as the denominator, including users with zero delivered orders.

## 4. Core features / screens
1. **Data ingestion and cleaning**
   - Accept the supplied dataset ZIP or an already-extracted input directory.
   - Normalize mixed timestamp formats: trailing `Z` means UTC and must be converted to IST; naive timestamps are interpreted as IST.
   - Normalize supported city aliases, deduplicate by `order_id`, exclude test orders from analysis, retain delivered orders and link refund rows to their original order.
   - Fail clearly on unmapped cities, conflicting duplicate timestamps, missing rider-hour costs or unlinked refund events.

2. **Business metrics**
   - Answer the 12 business questions in `TESTS.md`.
   - Calculate night/day AOV, on-time rate, refund rate and contribution margin.
   - Rank city net GMV and identify the weakest night contribution city.
   - Calculate night repeat rate and night orders per assigned experiment user.

3. **Unit economics**
   - Use the supplied cost sheet and hourly rider-cost table.
   - Include the full night-enabled store × calendar-night fixed-cost ledger, including store-nights with zero orders.
   - Make fixed-cost allocation assumptions visible; do not describe accounting allocation as a causal treatment effect.

4. **Experiment readout**
   - Compare free delivery with control for night orders per assigned user, conversion proxy, order frequency, AOV and contribution per assigned user.
   - Report uncertainty/statistical tests where implemented.
   - State that delivered-order data do not provide full session exposure or all attempted orders, so true session-to-order conversion cannot be inferred.

5. **Interactive dashboard**
   - Filters: city, hour band, week and experiment group.
   - KPI summary, weekly order/GMV trends, contribution build-up, city economics, order-level drill-down and filtered CSV download.
   - Explain how fixed night-store costs are allocated when a group filter is selected.

6. **Reproducible outputs**
   - CSV outputs, data-quality audit, experiment readout, JSON summary, SQLite database and SQL query file.
   - Analyst-facing report and CFO memo are deliverables, not application APIs.

## 5. Success criteria
- A clean run from the supplied ZIP produces the documented outputs without manual edits.
- All 12 business questions are reproducible from generated tables / SQLite.
- Night classification is correct after UTC-to-IST conversion.
- Store-night costs include zero-order nights.
- Dashboard filters update every displayed metric and table consistently.
- The dashboard clearly labels limitations and assumptions.

## 6. Out of scope
- Customer ordering, payments, delivery dispatch or rider tracking.
- Authentication, user accounts, role-based access or a production backend API.
- Live integrations, streaming ingestion or scheduled refresh.
- Predictive ML, LLM-generated decisions or automated pricing.
- Causal claims beyond the supplied randomized assignment and available outcomes.
- Inventing missing session, product-margin, spoilage, support or payment-cost data.

## 7. Product principles
Correctness and traceability take priority over visual polish. Keep calculations deterministic, preserve raw inputs, expose assumptions, and require human review of business recommendations.
