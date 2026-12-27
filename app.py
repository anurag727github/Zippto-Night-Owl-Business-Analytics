from pathlib import Path
import json
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title="Zippto Night Owl", layout="wide")
st.title("Zippto Night Owl | Unit Economics & Experiment")
st.caption("Delivered orders only • IST-normalized • Launch window from 28 Sep 2026 • Currency: INR (₹)")

P = Path("data/processed")
required = [
    P / "since_launch_orders.csv",
    P / "12_answers_with_queries.csv",
    P / "net_gmv_by_city.csv",
    P / "experiment_weekly.csv",
    P / "experiment_user_metrics.csv",
    P / "summary.json",
]
if not all(p.exists() for p in required):
    st.error("Processed data is missing. Run `python src/analyze.py --data <dataset.zip> --out data/processed` first.")
    st.stop()


@st.cache_data
def load_data():
    orders = pd.read_csv(P / "since_launch_orders.csv", parse_dates=["created_ist"])
    answers_df = pd.read_csv(P / "12_answers_with_queries.csv")
    users_df = pd.read_csv(
        P / "experiment_user_metrics.csv",
        usecols=["customer_id", "experiment_group", "city"],
    )
    orders = orders.merge(
        users_df[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
    )
    summary_data = json.loads((P / "summary.json").read_text(encoding="utf-8"))
    orders["week"] = orders["created_ist"].dt.to_period("W").astype(str)
    orders["hour_band"] = orders["hour"].apply(
        lambda h: "Night (00–03)" if 0 <= h <= 3 else "Day"
    )
    return orders, answers_df, users_df, summary_data


df, answers, user_metrics, summary = load_data()

cities = ["All"] + sorted(df["city"].dropna().unique().tolist())
bands = ["All", "Night (00–03)", "Day"]
weeks = ["All"] + sorted(df["week"].unique().tolist())
groups = ["All"] + sorted(df["experiment_group"].dropna().unique().tolist())
week_map = df[["week", "week_index"]].drop_duplicates().set_index("week")["week_index"].to_dict()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Delivered orders (16w)", f'{summary["clean_delivered_orders"]:,}')
c2.metric("Since-launch orders", f'{summary["since_launch_delivered_orders"]:,}')
c3.metric("Night share", f'{summary["night_share_pct"]:.2f}%')
c4.metric("Night CM / order", f'₹{summary["night_cm_per_order"]:.2f}')

st.subheader("Filters")
a, b, c, d = st.columns(4)
city_f = a.selectbox("City", cities)
band_f = b.selectbox("Hour band", bands)
week_f = c.selectbox("Week", weeks)
group_f = d.selectbox("Experiment group", groups)

f = df.copy()
if city_f != "All":
    f = f[f["city"] == city_f]
if band_f != "All":
    f = f[f["hour_band"] == band_f]
if week_f != "All":
    f = f[f["week"] == week_f]
if group_f != "All":
    f = f[f["experiment_group"] == group_f]

x1, x2, x3, x4, x5, x6 = st.columns(6)
x1.metric("Filtered orders", f"{len(f):,}")
x2.metric("GMV", f'₹{f["gmv"].sum():,.0f}' if len(f) else "₹0")
x3.metric("AOV", f'₹{f["gmv"].mean():,.2f}' if len(f) else "—")
x4.metric(
    "Contribution / order",
    f'₹{f["contribution_before_empty_store_cost"].mean():,.2f}' if len(f) else "—",
)
repeat = (f.groupby("customer_id").size().ge(2).mean() * 100) if len(f) else None
x5.metric("Repeat rate", f"{repeat:.1f}%" if repeat is not None else "—")
ontime = (100 * (f["delivered_minutes"] <= f["promised_minutes"]).mean()) if len(f) else None
x6.metric("On-time", f"{ontime:.1f}%" if ontime is not None else "—")

if band_f == "Day":
    st.caption("Day slice excludes night store fixed costs (₹0/order).")
elif group_f != "All":
    st.caption(
        "Note: Night store fixed costs (₹2,300/store/night) shown under an experiment group filter "
        "reflect proportional reporting allocation across night orders, not a causal treatment-specific cost."
    )

if len(f) == 0:
    st.info("No delivered orders match the selected filters.")
else:
    l, r = st.columns(2)
    with l:
        city_filtered = (
            f.groupby("city", as_index=False)["net_gmv"]
            .sum()
            .sort_values("net_gmv", ascending=False)
        )
        st.plotly_chart(
            px.bar(
                city_filtered,
                x="city",
                y="net_gmv",
                title="Net GMV by city (filtered)",
                labels={"net_gmv": "Net GMV (₹)", "city": "City"},
            ),
            width="stretch",
        )
    with r:
        hourly = f.groupby("hour", as_index=False).agg(
            orders=("order_id", "count"), gmv=("gmv", "sum")
        )
        st.plotly_chart(
            px.bar(
                hourly,
                x="hour",
                y="orders",
                title="Orders by IST hour (filtered)",
                labels={"orders": "Delivered orders", "hour": "IST hour"},
            ),
            width="stretch",
        )

    st.subheader("Contribution margin")
    cm_band = (
        f.groupby("hour_band", as_index=False)["contribution_before_empty_store_cost"]
        .mean()
        .rename(columns={"hour_band": "band", "contribution_before_empty_store_cost": "cm_per_order"})
    )
    st.plotly_chart(
        px.bar(
            cm_band,
            x="band",
            y="cm_per_order",
            title="Contribution margin per order (filtered)",
            labels={"cm_per_order": "₹ / order", "band": "Hour band"},
        ),
        width="stretch",
    )

st.subheader("Experiment: night orders per assigned user")
if band_f == "Day":
    st.info("Experiment readout tracks Night (00–03 IST) orders per assigned user. Select 'All' or 'Night (00–03)' to view.")
else:
    u_denom = user_metrics.copy()
    if city_f != "All":
        u_denom = u_denom[u_denom["city"] == city_f]
    if group_f != "All":
        u_denom = u_denom[u_denom["experiment_group"] == group_f]

    exp_orders_f = df[df["night"]].copy()
    if city_f != "All":
        exp_orders_f = exp_orders_f[exp_orders_f["city"] == city_f]
    if group_f != "All":
        exp_orders_f = exp_orders_f[exp_orders_f["experiment_group"] == group_f]
    if week_f != "All":
        exp_orders_f = exp_orders_f[exp_orders_f["week"] == week_f]
        target_weeks = [int(week_map[week_f])]
    else:
        target_weeks = sorted(df["week_index"].unique().tolist())

    denom_counts = u_denom.groupby("experiment_group").size().to_dict()
    weekly_rows = []
    for w_idx in target_weeks:
        for grp in sorted(denom_counts.keys()):
            denom = int(denom_counts[grp])
            n_orders = int(
                exp_orders_f[
                    (exp_orders_f["week_index"] == w_idx)
                    & (exp_orders_f["experiment_group"] == grp)
                ].shape[0]
            )
            weekly_rows.append(
                {
                    "week": int(w_idx),
                    "experiment_group": grp,
                    "night_orders": n_orders,
                    "assigned_users": denom,
                    "night_orders_per_user": (n_orders / denom) if denom else 0.0,
                }
            )
    weekly_filtered = pd.DataFrame(weekly_rows)
    if len(weekly_filtered):
        st.dataframe(weekly_filtered, width="stretch", hide_index=True)
        st.plotly_chart(
            px.line(
                weekly_filtered,
                x="week",
                y="night_orders_per_user",
                color="experiment_group",
                markers=True,
                title="Weekly night orders per assigned user (filtered)",
            ),
            width="stretch",
        )
    else:
        st.info("No assigned users match the selected filters.")

st.subheader("Order-level drill-down")
drill_cols = [
    c
    for c in [
        "order_id",
        "customer_id",
        "store_id",
        "city",
        "experiment_group",
        "created_ist",
        "hour",
        "gmv",
        "discount",
        "refund_gmv",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "store_cost_alloc",
        "contribution_before_empty_store_cost",
        "delivered_minutes",
        "promised_minutes",
    ]
    if c in f.columns
]
f_sorted = f[drill_cols].sort_values("created_ist", ascending=False)
st.download_button(
    label=f"Download filtered orders CSV ({len(f_sorted):,} rows)",
    data=f_sorted.to_csv(index=False).encode("utf-8"),
    file_name="zippto_filtered_orders.csv",
    mime="text/csv",
    disabled=(len(f_sorted) == 0),
)
st.dataframe(f_sorted.head(500), width="stretch", hide_index=True)

st.subheader("12 business answers and query text")
st.dataframe(answers, width="stretch", hide_index=True)
with st.expander("Metric definitions and caveats"):
    st.write(
        "Night = 00:00–03:59 IST. Since launch = 28 Sep 2026 inclusive. Only delivered non-test orders form the order denominator. Refund rows are linked using the -R suffix."
    )
    st.write(
        f'Fixed night store cost = ₹2,300/night-enabled store/night (₹{summary["night_store_cost_total"]:,.0f} total across {summary["night_store_count"]} stores × {summary["calendar_nights"]} nights; {summary["empty_store_nights"]} empty store-nights). Allocated across night orders only; Day orders incur ₹0.'
    )
    st.write(
        "Experiment denominators include all assigned users, including users with zero delivered orders. Delivered-order data do not provide session exposure, so buyer rate is not true session-to-order conversion."
    )
