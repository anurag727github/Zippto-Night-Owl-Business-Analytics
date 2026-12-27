# Agent Rules & Reusable Workflows

## 1. Operating rules
- Read `PRD.md`, `STACK.md`, `ARCHITECTURE.md`, `TASKS.md` and `TESTS.md` before implementation.
- Inspect the repository before assuming filenames or directory layout.
- First produce a short implementation plan and proposed diff. Wait for approval before broad edits.
- Work one milestone at a time; summarize changed files and test results after each milestone.
- Do not claim a test, deployment, upload or publication succeeded unless it was actually executed and verified.

## 2. Analytics correctness
- Treat the supplied dataset and cost files as the source of truth. Never fabricate missing fields or rows.
- Preserve raw inputs; write cleaned outputs separately.
- Use explicit, deterministic cleaning rules and document row counts before/after every exclusion.
- Interpret timestamps with source-aware rules: trailing `Z` = UTC; naive timestamps = IST. Convert before deriving hour, day or week.
- Night window is 00:00–03:59 IST, not 4 AM inclusive.
- Normalize only known city aliases. Fail loudly on unknown values.
- Deduplicate on `order_id` only after validating duplicate timestamps; retain the preferred app row when applicable.
- Link refund rows to base order IDs and attribute them to the original order, not the refund-event timestamp.
- Keep test orders out of business metrics.
- Preserve all assigned experiment users in denominators, including users with no orders.
- Include zero-order store-nights in fixed-cost calculations.
- Keep accounting allocation separate from causal experiment effects.
- Do not silently change the gross-margin, rider-cost, packaging-cost or fixed-store-cost formulas.

## 3. Code style
- Python: PEP 8, descriptive `snake_case` names, small functions, explicit inputs/outputs.
- Use `pathlib.Path` for filesystem paths.
- Use UTF-8 for text files and stable column names.
- Prefer vectorized pandas/NumPy operations over row loops for data transformations.
- Validate joins with expected cardinality where practical.
- Add comments for business rules, not obvious syntax.
- Keep SQL readable; use explicit aliases and stable sort order.
- Avoid adding dependencies unless necessary; explain each new dependency.

## 4. Security and privacy
- Never commit API keys, passwords, tokens, personal customer data or environment files containing secrets.
- Do not expose raw customer identifiers in screenshots, public reports or demo output unless explicitly permitted.
- Check dataset redistribution rights before pushing raw data to a public repository.
- Do not execute untrusted shell commands, scripts or notebooks without inspection.
- Do not add telemetry, external data transfer or network calls without explicit approval.

## 5. Dashboard rules
- Keep filters consistent across KPIs, charts and detail tables.
- Show the selected date/time scope and currency assumptions.
- Make fixed-cost allocation visible and explain group-filter allocation as reporting logic, not causal treatment-specific cost.
- Handle empty filter results without exceptions or misleading NaN/inf values.
- Do not label a conversion proxy as session conversion.

## 6. AI use
- AI may assist with scaffolding, code review and explanations; calculations must be independently reproducible.
- Never let an LLM invent metric values, SQL results or causal conclusions.
- For every AI-generated calculation, trace it to executable code or SQL and validate it against deterministic outputs.
- Keep human review for CFO recommendations and business decisions.
