import json
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.analyze import run

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
DB_PATH = ROOT / "zippto_analysis.sqlite"
SQL_PATH = ROOT / "sql" / "analysis_queries.sql"
REPORT_PATH = ROOT / "reports" / "analysis_report.md"


def _make_synthetic_dataset(base: Path) -> Path:
    d = base / "in"
    d.mkdir(parents=True, exist_ok=True)
    orders = pd.DataFrame([
        {
            "order_id": "O1", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-28T19:30:00Z", "source_system": "app",
            "status": "DELIVERED", "gmv": 500, "discount": 0, "delivery_fee": 20,
            "promo_code": "", "promised_minutes": 30, "delivered_minutes": 25, "is_test": False,
        },
        {
            "order_id": "O2", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "blr", "created_at": "2026-09-29 01:30:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 400, "discount": 0, "delivery_fee": 20,
            "promo_code": "", "promised_minutes": 30, "delivered_minutes": 28, "is_test": False,
        },
        {
            "order_id": "O3", "customer_id": "C2", "store_id": "S1", "rider_id": "R2",
            "city": "Bengaluru", "created_at": "2026-09-29 10:00:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 600, "discount": 0, "delivery_fee": 10,
            "promo_code": "", "promised_minutes": 30, "delivered_minutes": 20, "is_test": False,
        },
        {
            "order_id": "O4", "customer_id": "C2", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-30 01:00:00", "source_system": "app",
            "status": "DELIVERED", "gmv": 450, "discount": 0, "delivery_fee": 20,
            "promo_code": "", "promised_minutes": 30, "delivered_minutes": 25, "is_test": False,
        },
        {
            "order_id": "O1-R", "customer_id": "C1", "store_id": "S1", "rider_id": "R1",
            "city": "Bengaluru", "created_at": "2026-09-29 02:00:00", "source_system": "app",
            "status": "REFUNDED", "gmv": -50, "discount": 0, "delivery_fee": 0,
            "promo_code": "", "promised_minutes": 30, "delivered_minutes": 25, "is_test": False,
        },
    ])
    stores = pd.DataFrame([{"store_id": "S1", "city": "Bengaluru", "night_enabled": True}])
    customers = pd.DataFrame([
        {"customer_id": "C1", "city": "Bengaluru"},
        {"customer_id": "C2", "city": "Bengaluru"},
        {"customer_id": "C3", "city": "Bengaluru"},
        {"customer_id": "C4", "city": "Bengaluru"},
    ])
    assignment = pd.DataFrame([
        {"customer_id": "C1", "experiment_group": "free_delivery"},
        {"customer_id": "C3", "experiment_group": "free_delivery"},
        {"customer_id": "C2", "experiment_group": "control"},
        {"customer_id": "C4", "experiment_group": "control"},
    ])
    rider = pd.DataFrame([{"hour": h, "rider_cost_per_order": 50.0} for h in range(24)])
    costs = {
        "packaging_cost_per_order": 10.0,
        "gross_margin_on_goods": 0.22,
        "night_store_cost_per_store_per_night_inr": 2300.0,
    }
    orders.to_csv(d / "orders.csv", index=False)
    stores.to_csv(d / "stores.csv", index=False)
    customers.to_csv(d / "customers.csv", index=False)
    assignment.to_csv(d / "experiment_assignment.csv", index=False)
    rider.to_csv(d / "cost_rider_by_hour.csv", index=False)
    (d / "cost_sheet.json").write_text(json.dumps(costs), encoding="utf-8")
    return d


class TestPipelineHardening(unittest.TestCase):
    def test_vectorized_store_cost_alloc(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = _make_synthetic_dataset(Path(tmp))
            out = Path(tmp) / "out"
            run(d, out)
            since = pd.read_csv(out / "since_launch_orders.csv").set_index("order_id")
            self.assertEqual(since.loc["O1", "store_cost_alloc"], 1150.0)
            self.assertEqual(since.loc["O2", "store_cost_alloc"], 1150.0)
            self.assertEqual(since.loc["O3", "store_cost_alloc"], 0.0)
            self.assertEqual(since.loc["O4", "store_cost_alloc"], 2300.0)

    def test_conflicting_duplicate_timestamps_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = _make_synthetic_dataset(Path(tmp))
            orders = pd.read_csv(d / "orders.csv")
            dup = orders.iloc[[0]].copy()
            dup["created_at"] = "2026-09-29 03:00:00"
            pd.concat([orders, dup], ignore_index=True).to_csv(d / "orders.csv", index=False)
            with self.assertRaisesRegex(ValueError, "Conflicting normalized timestamps"):
                run(d, Path(tmp) / "out")

    def test_orphan_refund_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = _make_synthetic_dataset(Path(tmp))
            orders = pd.read_csv(d / "orders.csv")
            orphan = orders.iloc[[4]].copy()
            orphan["order_id"] = "MISSING-R"
            pd.concat([orders, orphan], ignore_index=True).to_csv(d / "orders.csv", index=False)
            with self.assertRaisesRegex(ValueError, "orphan refund"):
                run(d, Path(tmp) / "out")

    def test_missing_rider_hour_cost_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = _make_synthetic_dataset(Path(tmp))
            rider = pd.read_csv(d / "cost_rider_by_hour.csv")
            rider[rider["hour"] != 1].to_csv(d / "cost_rider_by_hour.csv", index=False)
            with self.assertRaisesRegex(ValueError, "Missing rider cost"):
                run(d, Path(tmp) / "out")


class TestSQLiteAndConsistency(unittest.TestCase):
    def setUp(self):
        self.summary = json.loads((PROC / "summary.json").read_text(encoding="utf-8"))
        self.answers = pd.read_csv(PROC / "12_answers_with_queries.csv")
        self.report = REPORT_PATH.read_text(encoding="utf-8")
        self.conn = sqlite3.connect(DB_PATH)

    def tearDown(self):
        self.conn.close()

    def test_supported_sql_queries_execute_and_reconcile(self):
        sql_text = SQL_PATH.read_text(encoding="utf-8")
        blocks = re.split(r"(?=^-- Q\d+:)", sql_text, flags=re.M)
        results = {}
        for b in blocks:
            b = b.strip()
            if not b.startswith("-- Q"):
                continue
            q_key = b.splitlines()[0].split(":")[0].replace("-- ", "").strip()
            active = [l for l in b.splitlines() if not l.strip().startswith("--") and l.strip()]
            if not active:
                continue
            results[q_key] = self.conn.execute("\n".join(active)).fetchall()

        self.assertEqual(set(results.keys()), {"Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q12"})
        self.assertEqual(results["Q1"][0][0], self.summary["clean_delivered_orders"])
        self.assertAlmostEqual(results["Q3"][0][0], round(self.summary["night_share_pct"], 2), places=2)
        cm = {band: val for band, val in results["Q6"]}
        self.assertAlmostEqual(cm["night"], round(self.summary["night_cm_per_order"], 2), places=2)
        self.assertAlmostEqual(cm["day"], round(self.summary["day_cm_per_order"], 2), places=2)
        self.assertEqual(results["Q7"][0][0], self.summary["night_cm_by_city"][0]["city"])
        self.assertAlmostEqual(results["Q7"][0][2], round(self.summary["night_cm_by_city"][0]["night_cm_per_order"], 2), places=2)

    def test_cross_artifact_metrics_consistent(self):
        self.assertIn("316,981", self.report)
        self.assertIn("−₹24.36", self.report)
        self.assertIn("16.89%", self.report)
        self.assertIn("14.85%", self.report)
        self.assertEqual(len(self.answers), 12)
        city_gmv = pd.read_csv(PROC / "net_gmv_by_city.csv")
        night_cm = pd.read_csv(PROC / "night_cm_by_city.csv")
        self.assertEqual(city_gmv.iloc[0]["city"], self.summary["net_gmv_by_city"][0]["city"])
        self.assertAlmostEqual(city_gmv.iloc[0]["net_gmv"], self.summary["net_gmv_by_city"][0]["net_gmv"], places=2)
        self.assertEqual(night_cm.iloc[0]["city"], self.summary["night_cm_by_city"][0]["city"])
        self.assertAlmostEqual(
            night_cm.iloc[0]["night_cm_per_order"],
            self.summary["night_cm_by_city"][0]["night_cm_per_order"],
            places=2,
        )


class TestDashboard(unittest.TestCase):
    def test_dashboard_default_and_filtered(self):
        at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
        at.run()
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(len(at.get("download_button")), 1)
        self.assertEqual(len(at.get("plotly_chart")), 4)
        metrics = {m.label: m.value for m in at.metric}
        self.assertEqual(metrics["Night CM / order"], "₹-24.36")
        self.assertEqual(metrics["Filtered orders"], "173,726")

        at.selectbox[0].select("Hyderabad").run()
        at.selectbox[1].select("Night (00–03)").run()
        self.assertEqual(len(at.exception), 0)
        f_metrics = {m.label: m.value for m in at.metric}
        self.assertEqual(f_metrics["Filtered orders"], "5,061")
        self.assertEqual(f_metrics["Contribution / order"], "₹-54.67")

        at.selectbox[1].select("Day").run()
        at.selectbox[3].select("free_delivery").run()
        self.assertEqual(len(at.exception), 0)


if __name__ == "__main__":
    unittest.main()
