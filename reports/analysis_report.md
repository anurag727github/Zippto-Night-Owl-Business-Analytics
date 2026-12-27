# Zippto Night Owl — Analysis report

## Decision
**Do not scale the current midnight–4 AM operating model unchanged.** The supplied unit economics show night orders lose contribution while day orders generate positive contribution. Keep the experiment as a demand signal, but redesign the cost base and validate whether the observed order-frequency lift persists.

## 12 business questions — answers and query
The complete machine-generated answer table, including query text, is in `data/processed/12_answers_with_queries.csv`.

| # | Answer |
|---:|---|
| 1 | **316,981** cleaned delivered orders across all 16 weeks. |
| 2 | Net GMV since launch: **Bengaluru ₹32,123,771.74**, **Mumbai ₹29,164,027.49**, **Gurugram ₹17,017,372.66**, **Hyderabad ₹16,815,852.52**. |
| 3 | **16.89%** of delivered orders since launch were night orders (29,343 / 173,726). |
| 4 | AOV: **night ₹475.08**, **day ₹575.30**. |
| 5 | On-time: **night 80.31%**, **day 66.58%**. |
| 6 | Contribution margin/order: **night −₹24.36**, **day +₹94.88**. |
| 7 | **Hyderabad**, at **−₹54.67 per night order**. |
| 8 | **85.72%** night repeat rate (7,687 of 8,968 night customers placed 2+ night orders). |
| 9 | Refund rate: **night 2.72%**, **day 1.81%**. |
| 10 | **3,702** duplicate order rows removed. |
| 11 | **102,224** raw rows were UTC-stamped. |
| 12 | Free delivery **0.7467** night orders/assigned user; control **0.6501**; lift **14.85%**. |

## Data quality and cleaning

| Issue | Raw rows / affected | After deduplication | Treatment |
|---|---:|---:|---|
| Raw input | 340,249 | 336,547 | 3,702 repeated `order_id` rows removed |
| UTC-stamped timestamps | 102,224 | 101,137 | Convert `Z` timestamps from UTC to IST; naive values remain IST |
| City spelling/case variants | 102,359 | 101,238 | Normalize aliases/case to Mumbai, Bengaluru, Gurugram, Hyderabad |
| Test orders | 917 | 900 | Exclude `is_test=true`; 870 delivered test rows excluded from delivered base |
| Refund rows | 10,128 | 10,005 | Preserve negative `-R` rows and link to base order ID |
| Cancelled rows | 8,793 | 8,691 | Exclude from delivered-order analysis |

Duplicates can differ in source system, city spelling, and timestamp representation; timestamps are normalized before deduplication. The deduplicated delivered-status count is 317,851; excluding 870 delivered test rows gives the **316,981** cleaned delivered-order base. Refund rows are negative GMV records with an `-R` suffix. The suffix is removed to link each refund to its original delivered `order_id`; refund records are retained as adjustments, not treated as duplicate order rows. Cancelled and refunded transaction rows are excluded from delivered-order denominators. Refund GMV is linked back to the delivered order for net GMV, refund-rate and revenue calculations.

## Unit economics
Net revenue = 22% × (GMV + linked refund GMV − discount) + delivery fee.
Contribution = net revenue − rider cost by IST hour − packaging cost − night store cost allocation.

The supplied cost sheet specifies ₹7 packaging/order, ₹2,300 per night-enabled store per calendar night, and a 22% gross margin on goods. There are 16 night-enabled stores and 56 calendar nights in the since-launch analysis period, giving **₹2,060,800** total night store cost. Store-night cost is allocated over orders for that store-night; fixed costs for empty store-nights remain in the night cost total.

| Metric | Night | Day |
|---|---:|---:|
| Orders | 29,343 | 144,383 |
| Gross GMV | ₹13,940,154.26 | ₹83,063,651.18 |
| Refund GMV | −₹378,998.28 | −₹1,503,782.75 |
| Discounts | ₹318,078.94 | ₹1,693,106.82 |
| Net revenue | ₹3,253,201.95 | ₹19,736,432.55 |
| Rider cost | ₹1,701,894.00 | ₹5,026,270.00 |
| Packaging | ₹205,401.00 | ₹1,010,681.00 |
| Night store cost | ₹2,060,800.00 | ₹0.00 |
| Contribution margin/order | **−₹24.36** | **+₹94.88** |

Night service is not contribution-positive under the supplied cost assumptions. Better on-time performance at night (80.31% vs 66.58%) does not offset lower AOV, higher refund rate and the incremental fixed store cost.

## City night economics
| City | Night orders | Contribution/order |
|---|---:|---:|
| Bengaluru | 10,070 | −₹4.69 |
| Mumbai | 8,973 | −₹12.34 |
| Gurugram | 5,239 | −₹53.49 |
| Hyderabad | 5,061 | **−₹54.67** |

Hyderabad is the weakest city, closely followed by Gurugram. City-level store cost includes all night-enabled stores in that city for all calendar nights, not only store-nights with orders.

## Experiment readout
- Assigned users: 21,098 free-delivery; 20,902 control. Zero-order assigned users remain in the denominator.
- Primary metric: delivered night orders per assigned user.
- Free delivery: 0.7467; control: 0.6501; relative lift: **14.85%**.
- Absolute difference: 0.0966 night orders/user; 95% Welch CI **[0.0670, 0.1262]**, p < 0.001.
- Night-buyer conversion: 21.53% vs 21.18%; difference 0.35 percentage points, 95% normal CI **[−0.43, +1.14] pp**. This is not statistically significant.
- Night AOV: ₹475.54 vs ₹474.54; difference ₹0.99, 95% CI **[−₹4.19, +₹6.18]**, p=0.707. No evidence of AOV change.
- Total delivered orders per assigned user: 4.2006 vs 4.0714; difference 0.1292, 95% CI [0.0635, 0.1949], p<0.001.
- Overall delivered-order conversion: 89.50% vs 89.46%; difference 0.04 percentage points, 95% CI [−0.55, +0.63] pp, p=0.891. Night-buyer conversion: 21.53% vs 21.18%; difference 0.35 pp, 95% CI [−0.43, +1.14] pp, p=0.377. Neither conversion comparison is significant.
- Night AOV, compared at the user level among night buyers: ₹473.89 vs ₹474.34; difference −₹0.45, 95% CI [−₹6.45, +₹5.56], p=0.884. No evidence of a basket-value effect.
- Pre-launch delivered-order frequency was balanced: 3.408 vs 3.414 orders per assigned user; difference −0.0065, 95% CI [−0.0648, +0.0517], p=0.826. Pre-launch GMV per user was also balanced (p=0.534). City distribution across arms is balanced (chi-square p=0.492).
- Weekly night orders per assigned user: free-delivery 0.1084 in week 1, declining to 0.0842 in week 8; control 0.0794 in week 1, rising to 0.0843 in week 8. The treatment advantage fades to approximately zero by week 8, consistent with a novelty/decay risk.
- The treatment arm has lower variable contribution per assigned user in this delivered-order extract; the user-level Welch difference (free minus control) is approximately −₹14.45, 95% CI [−₹20.58, −₹8.31], p<0.001. This is not a full incremental profit estimate because treatment delivery-fee waivers, treatment-specific fees and any treatment cost accounting must be reconciled explicitly before decisioning.

## Risks and limitations
1. Experiment readout uses delivered orders, not app sessions or all attempted orders; conversion here means a user with at least one delivered order, not session-to-order conversion.
2. City balance is checked; assignment balance on unobserved factors cannot be proven from this extract.
3. The supplied gross-margin assumption is applied uniformly. Product-level margins, spoilage, support costs and payment costs are not present.
4. Refunds are linked by the `-R` suffix and included in net revenue; refund timing is not used to shift the order into a different cohort.
5. The analysis window ends with the latest supplied timestamp; weekly comparisons should be interpreted with the partial final week in mind.


## AI judgment (M7)
- **Where AI helped:** drafting the reproducible cleaning workflow, SQL templates, dashboard structure, experiment interpretation and CFO memo.
- **How outputs were checked:** all headline metrics were recomputed from the supplied CSVs with a deterministic pandas pipeline; row counts were reconciled before/after deduplication; UTC conversion was checked against the `Z` marker; refund links were validated through the `-R` base-order key; store-night costs were reconciled as 16 enabled stores × 56 nights × ₹2,300.
- **One place the first analytical draft was wrong:** an initial AOV significance comparison treated every night order as an independent observation. Since customers can place repeated orders, the final experiment AOV test uses each night-buying customer’s average night AOV as the unit of analysis. The conclusion remains unchanged: no statistically detectable AOV effect.
