from pathlib import Path
import argparse, json, zipfile
import numpy as np
import pandas as pd
from scipy import stats

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")
CITY_MAP = {
    "mumbai":"Mumbai", "bombay":"Mumbai",
    "bengaluru":"Bengaluru", "bangalore":"Bengaluru", "blr":"Bengaluru",
    "gurugram":"Gurugram", "gurgaon":"Gurugram",
    "hyderabad":"Hyderabad", "hyd":"Hyderabad"
}

def read_dataset(path):
    path = Path(path)
    if path.is_dir():
        root = path
    else:
        root = path.parent / "zippto_raw"
        root.mkdir(exist_ok=True)
        with zipfile.ZipFile(path) as z:
            z.extractall(root)
    return root

def welch(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    diff = a.mean() - b.mean()
    va, vb = a.var(ddof=1)/len(a), b.var(ddof=1)/len(b)
    se = np.sqrt(va+vb)
    df = (va+vb)**2 / (va**2/(len(a)-1) + vb**2/(len(b)-1))
    tcrit = stats.t.ppf(.975, df)
    p = stats.ttest_ind(a, b, equal_var=False).pvalue
    return {"difference":float(diff), "ci_low":float(diff-tcrit*se),
            "ci_high":float(diff+tcrit*se), "p_value":float(p)}

def run(data_path, out_dir):
    root = read_dataset(data_path)
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(root/"orders.csv")
    stores = pd.read_csv(root/"stores.csv")
    customers = pd.read_csv(root/"customers.csv")
    assignment = pd.read_csv(root/"experiment_assignment.csv")
    rider = pd.read_csv(root/"cost_rider_by_hour.csv")
    costs = json.loads((root/"cost_sheet.json").read_text())

    # Timestamp rule: values ending in Z are UTC and converted to IST;
    # timezone-naive values are already IST.
    utc_mask = raw["created_at"].astype(str).str.endswith("Z")
    raw["created_ist"] = pd.NaT
    raw.loc[utc_mask, "created_ist"] = (
        pd.to_datetime(raw.loc[utc_mask, "created_at"], utc=True)
          .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    )
    raw.loc[~utc_mask, "created_ist"] = pd.to_datetime(raw.loc[~utc_mask, "created_at"])
    raw["city_clean"] = raw["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
    if raw["city_clean"].isna().any():
        raise ValueError("Unmapped city values found; inspect raw city spellings.")

    # Validate duplicate order_ids do not have conflicting normalized IST timestamps.
    dup_ts_counts = raw.groupby("order_id")["created_ist"].nunique(dropna=False)
    conflicting_ids = dup_ts_counts[dup_ts_counts > 1].index.tolist()
    if conflicting_ids:
        raise ValueError(
            f"Conflicting normalized timestamps for {len(conflicting_ids)} duplicate order_id(s): "
            f"{conflicting_ids[:5]}"
        )

    raw["base_order_id"] = raw["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    raw_rows = len(raw)
    utc_rows = int(utc_mask.sum())
    duplicate_rows = int(raw.duplicated("order_id").sum())
    # Refund transactions have their own -R ID and must remain separate.
    clean = raw.drop_duplicates("order_id", keep="first").copy()
    test_raw = int(raw["is_test"].sum())
    test_dedup = int(clean["is_test"].sum())
    city_changed_rows = int((raw["city"] != raw["city_clean"]).sum())
    raw_status_counts = raw["status"].value_counts().to_dict()
    dedup_status_counts = clean["status"].value_counts().to_dict()
    delivered_test_rows_removed = int(((clean.status == "DELIVERED") & clean.is_test).sum())

    delivered = clean[(clean.status == "DELIVERED") & (~clean.is_test)].copy()
    refunds = clean[(clean.status == "REFUNDED") & (~clean.is_test)].copy()
    # Validate every non-test refund row (-R) links to a delivered base order_id.
    orphan_refunds = refunds[
        ~refunds["base_order_id"].isin(set(delivered["order_id"]))
    ]
    if not orphan_refunds.empty:
        raise ValueError(
            f"Found {len(orphan_refunds)} orphan refund row(s) without a delivered base order: "
            f"{orphan_refunds['order_id'].head(5).tolist()}"
        )
    refund_by_order = refunds.groupby("base_order_id")["gmv"].sum()
    delivered["refund_gmv"] = delivered["order_id"].map(refund_by_order).fillna(0.0)
    delivered["net_gmv"] = delivered["gmv"] + delivered["refund_gmv"]
    delivered["city"] = delivered["city_clean"]
    delivered["hour"] = delivered["created_ist"].dt.hour
    delivered["date"] = delivered["created_ist"].dt.date
    delivered["night"] = delivered["hour"].between(0, 3)
    since = delivered[delivered.created_ist >= LAUNCH].copy()

    rider_map = dict(zip(rider.hour, rider.rider_cost_per_order))
    since["rider_cost"] = since.hour.map(rider_map)
    missing_rider_hours = sorted(since.loc[since["rider_cost"].isna(), "hour"].unique().tolist())
    if missing_rider_hours:
        raise ValueError(f"Missing rider cost for IST hour(s): {missing_rider_hours}")
    since["packaging_cost"] = float(costs["packaging_cost_per_order"])
    margin_rate = float(costs["gross_margin_on_goods"])
    store_night_cost = float(costs["night_store_cost_per_store_per_night_inr"])
    since["net_revenue"] = margin_rate * (since.gmv + since.refund_gmv - since.discount) + since.delivery_fee

    stores["night_enabled"] = stores["night_enabled"].astype(bool)
    night_stores = stores[stores.night_enabled].copy()
    end_date = since.created_ist.max().normalize()
    dates = pd.date_range(LAUNCH.normalize(), end_date, freq="D")
    store_night_count = since[since.night].groupby(["store_id", "date"]).size()
    total_store_nights = len(night_stores) * len(dates)
    empty_store_nights = total_store_nights - len(store_night_count)
    since["store_cost_alloc"] = 0.0
    if since.night.any():
        night_keys = pd.MultiIndex.from_frame(since.loc[since.night, ["store_id", "date"]])
        night_counts = store_night_count.reindex(night_keys).to_numpy(dtype=float)
        since.loc[since.night, "store_cost_alloc"] = np.where(
            night_counts > 0, store_night_cost / night_counts, 0.0
        )
    empty_fixed_cost = empty_store_nights * store_night_cost
    since["contribution_before_empty_store_cost"] = (
        since.net_revenue - since.rider_cost - since.packaging_cost - since.store_cost_alloc
    )

    # Answer metrics
    city = since.groupby("city").agg(
        gross_gmv=("gmv","sum"), refund_gmv=("refund_gmv","sum"),
        delivered_orders=("order_id","size")
    )
    city["net_gmv"] = city.gross_gmv + city.refund_gmv
    city = city.sort_values("net_gmv", ascending=False).reset_index()
    night = since[since.night].copy()
    day = since[~since.night].copy()
    night_cm = (night.contribution_before_empty_store_cost.sum() - empty_fixed_cost) / len(night)
    day_cm = day.contribution_before_empty_store_cost.mean()
    q7 = []
    for c, g in night.groupby("city"):
        nstores = int((night_stores.city == c).sum())
        fixed = nstores * len(dates) * store_night_cost
        cm = ((g.net_revenue - g.rider_cost - g.packaging_cost).sum() - fixed) / len(g)
        q7.append({"city":c, "night_orders":len(g), "night_cm_per_order":cm})
    q7 = pd.DataFrame(q7).sort_values("night_cm_per_order").reset_index(drop=True)

    night_cust = night.groupby("customer_id").size()
    repeat_rate = float((night_cust >= 2).mean() * 100)
    night_refund_rate = float(-night.refund_gmv.sum()/night.gmv.sum()*100)
    day_refund_rate = float(-day.refund_gmv.sum()/day.gmv.sum()*100)

    # Experiment: denominator is every assigned user, including zero-order users.
    exp_orders = since.merge(assignment[["customer_id","experiment_group"]],
                             on="customer_id", how="left", validate="many_to_one")
    if exp_orders.experiment_group.isna().any():
        raise ValueError("Delivered since-launch customers missing experiment assignment.")
    user = assignment[["customer_id","experiment_group"]].merge(
        customers[["customer_id","city"]], on="customer_id", how="left"
    )
    user_metrics = exp_orders.groupby("customer_id").agg(
        night_orders=("night","sum"), total_orders=("order_id","size"),
        night_gmv=("gmv", lambda x: float(x[exp_orders.loc[x.index,"night"]].sum())),
        total_gmv=("gmv","sum"),
        contribution=("contribution_before_empty_store_cost","sum")
    ).reset_index()
    # Allocate fixed costs to night margin at the group level below; empty store nights
    # are common operating costs and are not assigned to a specific experiment arm.
    user = user.merge(user_metrics, on="customer_id", how="left")
    for col in ["night_orders","total_orders","night_gmv","total_gmv","contribution"]:
        user[col] = user[col].fillna(0)
    # Margin comparison uses variable contribution; common fixed store cost is reported
    # separately because it cannot be causally assigned by treatment arm.
    free = user[user.experiment_group=="free_delivery"]
    control = user[user.experiment_group=="control"]
    f_rate, c_rate = free.night_orders.mean(), control.night_orders.mean()
    lift = (f_rate/c_rate-1)*100
    primary = welch(free.night_orders, control.night_orders)
    conv_f, conv_c = (free.night_orders>0).mean(), (control.night_orders>0).mean()
    conv_se = np.sqrt(conv_f*(1-conv_f)/len(free) + conv_c*(1-conv_c)/len(control))
    conv_ci = [float(conv_f-conv_c-1.96*conv_se), float(conv_f-conv_c+1.96*conv_se)]
    night_user_aov = exp_orders[exp_orders.night].groupby(
        ["customer_id","experiment_group"]
    ).gmv.mean().reset_index()
    exp_aov = night_user_aov.groupby("experiment_group").gmv.mean().to_dict()
    aov_test = welch(
        night_user_aov[night_user_aov.experiment_group=="free_delivery"].gmv,
        night_user_aov[night_user_aov.experiment_group=="control"].gmv
    )
    freq_test = welch(free.total_orders, control.total_orders)
    margin_test = welch(free.contribution, control.contribution)
    city_balance = pd.crosstab(user.city, user.experiment_group)
    city_balance_p = float(stats.chi2_contingency(city_balance)[1])
    all_conv_f, all_conv_c = (free.total_orders>0).mean(), (control.total_orders>0).mean()
    all_conv_se = np.sqrt(all_conv_f*(1-all_conv_f)/len(free) + all_conv_c*(1-all_conv_c)/len(control))
    all_conv_ci = [float(all_conv_f-all_conv_c-1.96*all_conv_se),
                   float(all_conv_f-all_conv_c+1.96*all_conv_se)]
    all_conv_table = [[int((free.total_orders>0).sum()), int((free.total_orders==0).sum())],
                      [int((control.total_orders>0).sum()), int((control.total_orders==0).sum())]]
    all_conv_p = float(stats.chi2_contingency(all_conv_table, correction=False)[1])
    pre = delivered[delivered.created_ist < LAUNCH].merge(
        assignment[["customer_id","experiment_group"]], on="customer_id", how="right"
    )
    pre_user = pre.groupby(["customer_id","experiment_group"]).agg(
        pre_orders=("order_id","count"), pre_gmv=("gmv","sum")
    ).reset_index()
    pre_free = pre_user[pre_user.experiment_group=="free_delivery"]
    pre_control = pre_user[pre_user.experiment_group=="control"]
    pre_orders_test = welch(pre_free.pre_orders, pre_control.pre_orders)
    pre_gmv_test = welch(pre_free.pre_gmv, pre_control.pre_gmv)

    since["week_index"] = ((since.created_ist.dt.normalize()-LAUNCH.normalize()).dt.days//7)+1
    weekly_rows = []
    for w in sorted(since.week_index.unique()):
        for group in ["free_delivery","control"]:
            ids = set(assignment.loc[assignment.experiment_group==group,"customer_id"])
            n = int(since[(since.week_index==w)&since.night&
                          since.customer_id.isin(ids)].shape[0])
            denom = len(ids)
            weekly_rows.append({"week":int(w),"experiment_group":group,
                                "night_orders":n,"assigned_users":denom,
                                "night_orders_per_user":n/denom})
    weekly = pd.DataFrame(weekly_rows)

    # Save reproducible analytical tables.
    quality = pd.DataFrame([
        {"issue":"duplicate order rows","raw_rows":raw_rows,"rows_affected":duplicate_rows,"after_dedup_rows":len(clean),"fix":"deduplicate by order_id; retain separate -R refund IDs"},
        {"issue":"UTC-stamped timestamps","raw_rows":raw_rows,"rows_affected":utc_rows,"after_dedup_rows":int(clean.created_at.astype(str).str.endswith("Z").sum()),"fix":"convert Z timestamps UTC -> Asia/Kolkata; naive timestamps remain IST"},
        {"issue":"city spelling/case normalization","raw_rows":raw_rows,"rows_affected":city_changed_rows,"after_dedup_rows":int((clean.city != clean.city_clean).sum()),"fix":"map aliases and case variants to four canonical cities"},
        {"issue":"test orders","raw_rows":raw_rows,"rows_affected":test_raw,"after_dedup_rows":test_dedup,"fix":"exclude is_test=true from analysis"},
        {"issue":"refund rows","raw_rows":raw_rows,"rows_affected":int((raw.status=="REFUNDED").sum()),"after_dedup_rows":int((clean.status=="REFUNDED").sum()),"fix":"preserve negative -R rows and link to base order_id"},
        {"issue":"cancelled rows","raw_rows":raw_rows,"rows_affected":int((raw.status=="CANCELLED").sum()),"after_dedup_rows":int((clean.status=="CANCELLED").sum()),"fix":"exclude from delivered-order analysis"},
    ])
    quality.to_csv(out/"data_quality_checks.csv", index=False)
    delivered.to_csv(out/"clean_delivered_orders.csv", index=False)
    since.to_csv(out/"since_launch_orders.csv", index=False)
    city.to_csv(out/"net_gmv_by_city.csv", index=False)
    q7.to_csv(out/"night_cm_by_city.csv", index=False)
    weekly.to_csv(out/"experiment_weekly.csv", index=False)
    user.to_csv(out/"experiment_user_metrics.csv", index=False)

    answer_rows = [
      (1, f"{len(delivered):,} delivered orders", "SELECT COUNT(*) FROM clean_delivered_orders;"),
      (2, "; ".join(f"{r.city}: ₹{r.net_gmv:,.2f}" for r in city.itertuples()),
       "SELECT city, SUM(gmv + refund_gmv) AS net_gmv FROM since_launch_orders GROUP BY city ORDER BY net_gmv DESC;"),
      (3, f"{since.night.mean()*100:.2f}%", "SELECT 100.0*SUM(CASE WHEN hour BETWEEN 0 AND 3 THEN 1 ELSE 0 END)/COUNT(*) FROM since_launch_orders;"),
      (4, f"Night ₹{night.gmv.mean():,.2f}; day ₹{day.gmv.mean():,.2f}",
       "SELECT CASE WHEN hour BETWEEN 0 AND 3 THEN 'night' ELSE 'day' END band, AVG(gmv) FROM since_launch_orders GROUP BY band;"),
      (5, f"Night {100*(night.delivered_minutes<=night.promised_minutes).mean():.2f}%; day {100*(day.delivered_minutes<=day.promised_minutes).mean():.2f}%",
       "SELECT band, 100.0*AVG(CASE WHEN delivered_minutes<=promised_minutes THEN 1.0 ELSE 0.0 END) FROM since_launch_orders GROUP BY band;"),
      (6, f"Night ₹{night_cm:,.2f}/order; day ₹{day_cm:,.2f}/order",
       "SELECT band, (SUM(net_revenue-rider_cost-packaging_cost-store_cost_alloc)-CASE WHEN band='night' THEN :empty_store_night_cost ELSE 0 END)/COUNT(*) FROM since_launch_orders GROUP BY band;"),
      (7, f"{q7.iloc[0].city} (₹{q7.iloc[0].night_cm_per_order:,.2f}/night order)",
       "SELECT city, (SUM(net_revenue-rider_cost-packaging_cost)-night_store_cost_for_all_city_store_nights)/COUNT(*) FROM night_orders GROUP BY city ORDER BY 2 ASC LIMIT 1;"),
      (8, f"{repeat_rate:.2f}% ({int((night_cust>=2).sum()):,}/{len(night_cust):,} night customers)",
       "WITH c AS (SELECT customer_id, COUNT(*) n FROM since_launch_orders WHERE hour BETWEEN 0 AND 3 GROUP BY customer_id) SELECT 100.0*AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0.0 END) FROM c;"),
      (9, f"Night {night_refund_rate:.2f}%; day {day_refund_rate:.2f}%",
       "SELECT band, 100.0*(-SUM(refund_gmv))/SUM(gmv) FROM since_launch_orders GROUP BY band;"),
      (10, f"{duplicate_rows:,} duplicate order rows removed",
       "SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM raw_orders;"),
      (11, f"{utc_rows:,} raw rows stamped UTC",
       "SELECT COUNT(*) FROM raw_orders WHERE RIGHT(created_at,1)='Z';"),
      (12, f"Free {f_rate:.4f}; control {c_rate:.4f} night orders/assigned user; lift {lift:.2f}%",
       "SELECT experiment_group, SUM(night_orders)*1.0/COUNT(*) FROM experiment_user_metrics GROUP BY experiment_group;")
    ]
    answers = pd.DataFrame(answer_rows, columns=["question","answer","query"])
    answers.to_csv(out/"12_answers_with_queries.csv", index=False)

    summary = {
      "raw_rows":raw_rows, "duplicate_rows_removed":duplicate_rows, "utc_raw_rows":utc_rows,
      "raw_test_rows":test_raw, "deduplicated_test_rows":test_dedup,
      "delivered_test_rows_removed":delivered_test_rows_removed,
      "raw_status_counts":{k:int(v) for k,v in raw_status_counts.items()},
      "deduplicated_status_counts":{k:int(v) for k,v in dedup_status_counts.items()},
      "city_spellings_changed_raw_rows":city_changed_rows,
      "deduplicated_rows":len(clean), "clean_delivered_orders":len(delivered),
      "since_launch_delivered_orders":len(since), "since_launch_night_orders":len(night),
      "since_launch_day_orders":len(day),
      "night_share_pct":float(since.night.mean()*100),
      "night_aov":float(night.gmv.mean()), "day_aov":float(day.gmv.mean()),
      "night_on_time_pct":float((night.delivered_minutes<=night.promised_minutes).mean()*100),
      "day_on_time_pct":float((day.delivered_minutes<=day.promised_minutes).mean()*100),
      "night_cm_per_order":float(night_cm), "day_cm_per_order":float(day_cm),
      "night_store_cost_total":float(total_store_nights*store_night_cost),
      "night_store_count":int(len(night_stores)), "calendar_nights":int(len(dates)),
      "empty_store_nights":int(empty_store_nights),
      "night_repeat_rate_pct":repeat_rate, "night_refund_rate_pct":night_refund_rate,
      "day_refund_rate_pct":day_refund_rate,
      "experiment":{
        "free_users":int(len(free)), "control_users":int(len(control)),
        "free_night_orders_per_user":float(f_rate),
        "control_night_orders_per_user":float(c_rate), "lift_pct":float(lift),
        "primary_difference_ci":primary, "night_buyer_rate_free":float(conv_f),
        "night_buyer_rate_control":float(conv_c), "night_buyer_rate_diff_ci":conv_ci,
        "all_order_conversion_free":float(all_conv_f),
        "all_order_conversion_control":float(all_conv_c),
        "all_order_conversion_diff_ci":all_conv_ci, "all_order_conversion_p":all_conv_p,
        "pre_launch_orders_per_user_free":float(pre_free.pre_orders.mean()),
        "pre_launch_orders_per_user_control":float(pre_control.pre_orders.mean()),
        "pre_launch_orders_test":pre_orders_test, "pre_launch_gmv_test":pre_gmv_test,
        "night_aov_free":float(exp_aov["free_delivery"]),
        "night_aov_control":float(exp_aov["control"]), "night_aov_test":aov_test,
        "frequency_test":freq_test, "variable_margin_per_user_test":margin_test,
        "city_randomization_p":city_balance_p
      },
      "night_cm_by_city":q7.to_dict(orient="records"),
      "net_gmv_by_city":city.to_dict(orient="records")
    }
    (out/"summary.json").write_text(json.dumps(summary, indent=2))
    print(answers.to_string(index=False))
    print("\nSummary written to", out/"summary.json")
    return summary

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--data", required=True, help="Dataset ZIP or extracted dataset directory")
    p.add_argument("--out", default="data/processed")
    a=p.parse_args()
    run(a.data,a.out)
