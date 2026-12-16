"""Small, beginner-readable data and calculation helpers for the tracker."""

import json
import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path


EXPENSE_CATEGORIES = [
    "Food", "Transport", "Housing", "Bills", "Shopping", "Health",
    "Education", "Entertainment", "Other",
]
INCOME_CATEGORIES = ["Salary", "Freelance", "Business", "Investment", "Other"]
if getattr(sys, "frozen", False):
    PROJECT_DIRECTORY = Path(sys.executable).resolve().parent
else:
    PROJECT_DIRECTORY = Path(__file__).resolve().parent

DATA_FILE = Path(
    os.environ.get("EXPENSES_TRACKER_DATA", PROJECT_DIRECTORY / "instance" / "tracker_data.json")
)


def month_shift(month, offset):
    """Move a YYYY-MM month forward or backward by offset months."""
    year, number = (int(part) for part in month.split("-"))
    absolute = year * 12 + number - 1 + offset
    return f"{absolute // 12:04d}-{absolute % 12 + 1:02d}"


def month_items(items, month):
    return [item for item in items if item.get("date", "").startswith(month)]


def _demo_data():
    today = date.today()
    first_day = today.replace(day=1)

    def safe_day(days_ago, keep_in_current_month=False):
        candidate = today - timedelta(days=days_ago)
        if keep_in_current_month:
            candidate = max(candidate, first_day)
        return candidate.isoformat()

    transactions = []

    def record(description, kind, category, amount, days_ago, notes="", keep_in_current_month=False):
        transactions.append({
            "id": uuid.uuid4().hex[:12],
            "description": description,
            "type": kind,
            "category": category,
            "amount": float(amount),
            "date": safe_day(days_ago, keep_in_current_month),
            "notes": notes,
        })

    # Clearly fictional entries give the first screen useful demo content.
    record("Monthly salary", "Income", "Salary", 48000, 8, "Sample income", True)
    record("House rent", "Expense", "Housing", 14500, 7, "Sample expense", True)
    record("Grocery market", "Expense", "Food", 2860, 3, "Sample expense", True)
    record("Metro and cab", "Expense", "Transport", 740, 4, "Sample expense", True)
    record("Electricity bill", "Expense", "Bills", 1680, 10, "Sample expense", True)
    record("Learning subscription", "Expense", "Education", 799, 2, "Sample expense", True)
    record("Dinner with friends", "Expense", "Entertainment", 1250, 1, "Sample expense", True)
    record("Freelance design task", "Income", "Freelance", 5200, 5, "Sample income", True)

    # A few earlier months make the six-month comparison visible at first run.
    for offset, salary, groceries, travel, bills in [
        (35, 46000, 3100, 1100, 2100),
        (65, 45500, 2750, 950, 1850),
        (95, 45000, 3300, 1250, 1950),
        (125, 44500, 2950, 900, 2200),
        (155, 44000, 3000, 1050, 1900),
    ]:
        record("Monthly salary", "Income", "Salary", salary, offset, "Sample income")
        record("Groceries", "Expense", "Food", groceries, offset - 2, "Sample expense")
        record("Travel", "Expense", "Transport", travel, offset - 4, "Sample expense")
        record("Household bills", "Expense", "Bills", bills, offset - 6, "Sample expense")
        record("House rent", "Expense", "Housing", 14000, offset - 1, "Sample expense")

    return {
        "transactions": transactions,
        "budgets": {
            "Food": 8000,
            "Transport": 3500,
            "Housing": 15000,
            "Bills": 4000,
            "Shopping": 5000,
            "Health": 3000,
            "Education": 2500,
            "Entertainment": 3500,
            "Other": 2500,
        },
        "goals": [
            {"id": uuid.uuid4().hex[:12], "name": "Emergency fund", "target": 50000, "saved": 18500, "deadline": ""},
            {"id": uuid.uuid4().hex[:12], "name": "New laptop", "target": 65000, "saved": 24000, "deadline": ""},
        ],
    }


def save_data(data):
    """Write the complete app data to a local JSON file."""
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = DATA_FILE.with_suffix(".tmp")
    temporary_file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary_file.replace(DATA_FILE)


def get_data():
    """Load saved data, creating fictional sample data on the first run."""
    if not DATA_FILE.exists():
        data = _demo_data()
        save_data(data)
        return data
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        raise RuntimeError(f"Could not read saved tracker data at {DATA_FILE}.") from error
    if not all(key in data for key in ("transactions", "budgets", "goals")):
        raise RuntimeError("The saved tracker data is incomplete. Restore the original JSON file or remove it to create fresh demo data.")
    return data


def add_item(data, collection, values):
    item_id = uuid.uuid4().hex[:12]
    item = dict(values)
    item["id"] = item_id
    data[collection].append(item)
    return item_id


def set_item(data, collection, item_id, values):
    for index, item in enumerate(data[collection]):
        if item["id"] == item_id:
            data[collection][index] = dict(values)
            return True
    return False


def remove_item(data, collection, item_id):
    original_count = len(data[collection])
    data[collection] = [item for item in data[collection] if item["id"] != item_id]
    return len(data[collection]) != original_count

