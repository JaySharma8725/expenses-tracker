"""Feature-level tests for Expenses Tracker, using Flask's built-in test client."""

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import tracker
from app import app


class ExpensesTrackerFeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_data_file = tracker.DATA_FILE
        tracker.DATA_FILE = Path(self.temp_dir.name) / "tracker_data.json"
        app.config.update(TESTING=True, SECRET_KEY="test-secret")
        self.client = app.test_client()
        self.month = date.today().strftime("%Y-%m")
        self.today = date.today().isoformat()
        tracker.get_data()  # Creates isolated fictional sample records for this test.

    def tearDown(self):
        tracker.DATA_FILE = self.original_data_file
        self.temp_dir.cleanup()

    def transaction_form(self, **overrides):
        values = {
            "description": "Test notebook",
            "type": "Expense",
            "category": "Education",
            "amount": "650.00",
            "date": self.today,
            "notes": "Feature test record",
        }
        values.update(overrides)
        return values

    def test_all_main_pages_and_favicon_render(self):
        for path in ("/", "/transactions", "/budgets", "/goals", "/reports"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        favicon = self.client.get("/static/favicon.svg")
        self.assertEqual(favicon.status_code, 200)
        self.assertIn("svg", favicon.content_type)
        favicon.close()

    def test_transaction_create_search_edit_delete_and_persistence(self):
        form = self.transaction_form()
        response = self.client.post("/transactions/new", data=form, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Transaction added and saved", response.data)
        saved = next(item for item in tracker.get_data()["transactions"] if item["description"] == "Test notebook")

        filtered = self.client.get(
            "/transactions",
            query_string={"month": self.month, "q": "notebook", "type": "Expense", "category": "Education"},
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertIn(b"Test notebook", filtered.data)
        self.assertEqual(self.client.get(f"/transactions/{saved['id']}/edit").status_code, 200)

        changed = self.transaction_form(description="Updated notebook", amount="720.50")
        edited = self.client.post(f"/transactions/{saved['id']}/edit", data=changed, follow_redirects=True)
        self.assertEqual(edited.status_code, 200)
        saved_after_edit = next(item for item in tracker.get_data()["transactions"] if item["id"] == saved["id"])
        self.assertEqual(saved_after_edit["description"], "Updated notebook")
        self.assertEqual(saved_after_edit["amount"], 720.5)

        deleted = self.client.post(
            f"/transactions/{saved['id']}/delete", data={"month": self.month}, follow_redirects=True,
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertNotIn(saved["id"], {item["id"] for item in tracker.get_data()["transactions"]})

    def test_income_and_invalid_transaction_inputs(self):
        income = self.transaction_form(
            description="Part-time work", type="Income", category="Freelance", amount="1800.50",
        )
        response = self.client.post("/transactions/new", data=income, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Part-time work", response.data)

        count_before = len(tracker.get_data()["transactions"])
        bad_amount = self.client.post("/transactions/new", data=self.transaction_form(amount="0"))
        self.assertEqual(bad_amount.status_code, 400)
        bad_category = self.client.post(
            "/transactions/new",
            data=self.transaction_form(type="Income", category="Food"),
        )
        self.assertEqual(bad_category.status_code, 400)
        bad_date = self.client.post("/transactions/new", data=self.transaction_form(date="not-a-date"))
        self.assertEqual(bad_date.status_code, 400)
        self.assertEqual(len(tracker.get_data()["transactions"]), count_before)

    def test_budget_set_limit_reached_over_limit_remove_and_validation(self):
        page = self.client.get(f"/budgets?month={self.month}")
        self.assertEqual(page.status_code, 200)

        self.client.post("/budgets", data={"month": self.month, "category": "Food", "limit": "1000"})
        self.assertEqual(tracker.get_data()["budgets"]["Food"], 1000)
        over = self.client.get(f"/budgets?month={self.month}")
        self.assertIn(b"Over limit", over.data)

        self.client.post("/budgets", data={"month": self.month, "category": "Food", "limit": "2860"})
        reached = self.client.get(f"/budgets?month={self.month}")
        self.assertIn(b"Limit reached", reached.data)

        self.client.post("/budgets", data={"month": self.month, "category": "Food", "limit": "0"})
        self.assertNotIn("Food", tracker.get_data()["budgets"])
        self.client.post("/budgets", data={"month": self.month, "category": "Food", "limit": "-5"})
        self.assertNotIn("Food", tracker.get_data()["budgets"])

    def test_goal_create_contribute_invalid_amount_and_delete(self):
        deadline = (date.today() + timedelta(days=30)).isoformat()
        created = self.client.post(
            "/goals", data={"name": "Test trip", "target": "12000", "deadline": deadline}, follow_redirects=True,
        )
        self.assertEqual(created.status_code, 200)
        goal = next(item for item in tracker.get_data()["goals"] if item["name"] == "Test trip")
        self.assertIn(b"Test trip", created.data)

        contribution = self.client.post(
            f"/goals/{goal['id']}/contribute", data={"amount": "1500"}, follow_redirects=True,
        )
        self.assertEqual(contribution.status_code, 200)
        updated = next(item for item in tracker.get_data()["goals"] if item["id"] == goal["id"])
        self.assertEqual(updated["saved"], 1500)

        invalid = self.client.post(f"/goals/{goal['id']}/contribute", data={"amount": "0"}, follow_redirects=True)
        self.assertEqual(invalid.status_code, 200)
        unchanged = next(item for item in tracker.get_data()["goals"] if item["id"] == goal["id"])
        self.assertEqual(unchanged["saved"], 1500)

        deleted = self.client.post(f"/goals/{goal['id']}/delete", follow_redirects=True)
        self.assertEqual(deleted.status_code, 200)
        self.assertNotIn(goal["id"], {item["id"] for item in tracker.get_data()["goals"]})

    def test_reports_csv_export_and_month_handling(self):
        report = self.client.get(f"/reports?month={self.month}")
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"Expense breakdown", report.data)
        self.assertIn(b"Grocery market", report.data)

        export = self.client.get(f"/reports/export.csv?month={self.month}")
        self.assertEqual(export.status_code, 200)
        self.assertTrue(export.content_type.startswith("text/csv"))
        self.assertIn("expenses-tracker-" + self.month + ".csv", export.headers["Content-Disposition"])
        csv_text = export.get_data(as_text=True)
        self.assertTrue(csv_text.startswith("\ufeffDate,Type,Description,Category,Amount (INR),Notes"))
        self.assertIn("Grocery market", csv_text)

        invalid_month = self.client.get("/reports?month=not-a-month")
        self.assertEqual(invalid_month.status_code, 200)
        next_month = tracker.month_shift("2026-12", 1)
        self.assertEqual(next_month, "2027-01")

    def test_future_month_has_no_false_zero_forecast_and_missing_records_return_404(self):
        future_month = tracker.month_shift(self.month, 1)
        dashboard = self.client.get(f"/?month={future_month}")
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("This estimate appears after the selected month begins.".encode(), dashboard.data)
        self.assertEqual(self.client.get("/transactions/no-such-record/edit").status_code, 404)


if __name__ == "__main__":
    unittest.main()

