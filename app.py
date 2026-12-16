"""Flask routes for the Expenses Tracker academic prototype."""

import csv
import io
import os
import sys
import threading
import webbrowser
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Flask, abort, flash, make_response, redirect, render_template, request, url_for

from tracker import (
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
    add_item,
    get_data,
    month_items,
    month_shift,
    remove_item,
    save_data,
    set_item,
)


RESOURCE_DIRECTORY = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
app = Flask(
    __name__,
    template_folder=str(RESOURCE_DIRECTORY / "templates"),
    static_folder=str(RESOURCE_DIRECTORY / "static"),
)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "expenses-tracker-demo-key")
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024


def money(value):
    """Format an amount for the dashboard and tables."""
    return f"₹{float(value or 0):,.2f}"


app.jinja_env.filters["money"] = money


@app.context_processor
def common_template_values():
    return {
        "current_month": date.today().strftime("%Y-%m"),
        "month_value": valid_month(request.args.get("month")),
        "expense_categories": EXPENSE_CATEGORIES,
        "income_categories": INCOME_CATEGORIES,
    }


def valid_month(value):
    """Return a safe YYYY-MM value, falling back to the current month."""
    try:
        return datetime.strptime(value or "", "%Y-%m").strftime("%Y-%m")
    except ValueError:
        return date.today().strftime("%Y-%m")


def totals(items):
    income = round(sum(float(item["amount"]) for item in items if item["type"] == "Income"), 2)
    expenses = round(sum(float(item["amount"]) for item in items if item["type"] == "Expense"), 2)
    balance = round(income - expenses, 2)
    savings_rate = round((balance / income) * 100, 1) if income else 0
    return {"income": income, "expenses": expenses, "balance": balance, "savings_rate": savings_rate}


def category_breakdown(items):
    totals_by_category = {}
    for item in items:
        if item["type"] == "Expense":
            category = item["category"]
            totals_by_category[category] = totals_by_category.get(category, 0) + float(item["amount"])
    return sorted(
        ({"name": name, "amount": round(amount, 2)} for name, amount in totals_by_category.items()),
        key=lambda row: row["amount"],
        reverse=True,
    )


def budget_view(data, items):
    spent_by_category = {row["name"]: row["amount"] for row in category_breakdown(items)}
    cards = []
    for category in EXPENSE_CATEGORIES:
        limit = float(data["budgets"].get(category, 0))
        spent = spent_by_category.get(category, 0)
        percent = (spent / limit * 100) if limit else 0
        if not limit:
            status = "not-set"
            message = "Set a monthly limit to start tracking."
        elif spent > limit:
            status = "over"
            message = f"Over budget by {money(spent - limit)}."
        elif spent == limit:
            status = "reached"
            message = "This budget limit has been reached."
        elif percent >= 80:
            status = "near"
            message = f"{money(limit - spent)} left; you are nearing this limit."
        else:
            status = "on-track"
            message = f"{money(limit - spent)} left in this budget."
        cards.append({
            "category": category,
            "limit": limit,
            "spent": spent,
            "percent": round(percent, 1),
            "bar_percent": min(round(percent, 1), 100),
            "status": status,
            "message": message,
        })
    return cards


def transaction_values(form):
    values = {
        "description": form.get("description", "").strip(),
        "type": form.get("type", "Expense").strip(),
        "category": form.get("category", "").strip(),
        "amount": form.get("amount", "").strip(),
        "date": form.get("date", "").strip(),
        "notes": form.get("notes", "").strip(),
    }
    errors = []
    allowed_categories = EXPENSE_CATEGORIES if values["type"] == "Expense" else INCOME_CATEGORIES
    if values["type"] not in ("Expense", "Income"):
        errors.append("Choose Expense or Income.")
    if not values["description"] or len(values["description"]) > 70:
        errors.append("Add a description between 1 and 70 characters.")
    if values["category"] not in allowed_categories:
        errors.append("Choose a category that matches the transaction type.")
    try:
        amount = Decimal(values["amount"]).quantize(Decimal("0.01"))
        if amount <= 0 or amount > Decimal("100000000"):
            errors.append("Enter an amount greater than 0 and below ₹10 crore.")
    except (InvalidOperation, ValueError):
        amount = Decimal("0.00")
        errors.append("Enter a valid amount.")
    try:
        datetime.strptime(values["date"], "%Y-%m-%d")
    except ValueError:
        errors.append("Choose a valid transaction date.")
    if len(values["notes"]) > 280:
        errors.append("Keep notes under 280 characters.")
    if errors:
        return None, errors
    values["amount"] = float(amount)
    return values, []


@app.get("/")
def dashboard():
    month = valid_month(request.args.get("month"))
    data = get_data()
    selected_items = month_items(data["transactions"], month)
    summary = totals(selected_items)
    breakdown = category_breakdown(selected_items)
    budget_cards = budget_view(data, selected_items)

    trend = []
    peak = 1
    for offset in reversed(range(6)):
        trend_month = month_shift(month, -offset)
        trend_totals = totals(month_items(data["transactions"], trend_month))
        peak = max(peak, trend_totals["income"], trend_totals["expenses"])
        trend.append({"month": trend_month, "label": datetime.strptime(trend_month, "%Y-%m").strftime("%b"), **trend_totals})
    for point in trend:
        point["income_height"] = max(3, round(point["income"] / peak * 100))
        point["expense_height"] = max(3, round(point["expenses"] / peak * 100))

    selected_date = datetime.strptime(month, "%Y-%m").date()
    if month == date.today().strftime("%Y-%m"):
        elapsed_days = date.today().day
        next_month = month_shift(month, 1)
        month_days = (datetime.strptime(next_month + "-01", "%Y-%m-%d").date() - selected_date.replace(day=1)).days
        forecast = round(summary["expenses"] / elapsed_days * month_days, 2) if elapsed_days else 0
    elif month < date.today().strftime("%Y-%m"):
        forecast = summary["expenses"]
    else:
        forecast = None

    return render_template(
        "dashboard.html",
        page_title="Overview",
        active_page="overview",
        month=month,
        summary=summary,
        selected_items=selected_items,
        recent=sorted(selected_items, key=lambda item: item["date"], reverse=True)[:6],
        breakdown=breakdown[:5],
        trend=trend,
        budget_cards=budget_cards,
        forecast=forecast,
        expense_count=sum(1 for item in selected_items if item["type"] == "Expense"),
    )


@app.get("/transactions")
def transactions():
    month = valid_month(request.args.get("month"))
    query = request.args.get("q", "").strip().lower()
    kind = request.args.get("type", "All")
    category = request.args.get("category", "All")
    data = get_data()
    items = month_items(data["transactions"], month)
    if kind in ("Expense", "Income"):
        items = [item for item in items if item["type"] == kind]
    if category != "All":
        items = [item for item in items if item["category"] == category]
    if query:
        items = [item for item in items if query in item["description"].lower() or query in item["notes"].lower()]
    items.sort(key=lambda item: (item["date"], item["id"]), reverse=True)
    return render_template(
        "transactions.html",
        page_title="Transactions",
        active_page="transactions",
        month=month,
        items=items,
        query=query,
        kind=kind,
        category=category,
        all_categories=EXPENSE_CATEGORIES + [name for name in INCOME_CATEGORIES if name not in EXPENSE_CATEGORIES],
    )


@app.route("/transactions/new", methods=["GET", "POST"])
def new_transaction():
    if request.method == "POST":
        values, errors = transaction_values(request.form)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "transaction_form.html", page_title="New transaction", active_page="transactions",
                item=request.form, is_edit=False,
            ), 400
        data = get_data()
        values["id"] = add_item(data, "transactions", values)
        save_data(data)
        flash("Transaction added and saved.", "success")
        return redirect(url_for("transactions", month=values["date"][:7]))
    return render_template(
        "transaction_form.html",
        page_title="New transaction",
        active_page="transactions",
        item={"type": "Expense", "category": "Food", "date": date.today().isoformat()},
        is_edit=False,
    )


@app.route("/transactions/<item_id>/edit", methods=["GET", "POST"])
def edit_transaction(item_id):
    data = get_data()
    item = next((row for row in data["transactions"] if row["id"] == item_id), None)
    if item is None:
        abort(404)
    if request.method == "POST":
        values, errors = transaction_values(request.form)
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "transaction_form.html", page_title="Edit transaction", active_page="transactions",
                item=request.form, is_edit=True,
            ), 400
        values["id"] = item_id
        set_item(data, "transactions", item_id, values)
        save_data(data)
        flash("Transaction updated.", "success")
        return redirect(url_for("transactions", month=values["date"][:7]))
    return render_template(
        "transaction_form.html", page_title="Edit transaction", active_page="transactions",
        item=item, is_edit=True,
    )


@app.post("/transactions/<item_id>/delete")
def delete_transaction(item_id):
    data = get_data()
    if not remove_item(data, "transactions", item_id):
        abort(404)
    save_data(data)
    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions", month=valid_month(request.form.get("month"))))


@app.route("/budgets", methods=["GET", "POST"])
def budgets():
    month = valid_month(request.values.get("month"))
    data = get_data()
    if request.method == "POST":
        category = request.form.get("category", "")
        try:
            limit = Decimal(request.form.get("limit", "")).quantize(Decimal("0.01"))
            if category not in EXPENSE_CATEGORIES or limit < 0 or limit > Decimal("100000000"):
                raise ValueError
        except (InvalidOperation, ValueError):
            flash("Choose an expense category and enter a valid limit of ₹0 or more.", "error")
            return redirect(url_for("budgets", month=month))
        if limit == 0:
            data["budgets"].pop(category, None)
            flash(f"{category} budget removed.", "success")
        else:
            data["budgets"][category] = float(limit)
            flash(f"{category} monthly budget saved.", "success")
        save_data(data)
        return redirect(url_for("budgets", month=month))

    items = month_items(data["transactions"], month)
    cards = budget_view(data, items)
    total_limit = sum(card["limit"] for card in cards)
    total_spent = sum(card["spent"] for card in cards)
    return render_template(
        "budgets.html", page_title="Budgets", active_page="budgets", month=month,
        cards=cards, total_limit=total_limit, total_spent=total_spent,
    )


@app.route("/goals", methods=["GET", "POST"])
def goals():
    data = get_data()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        deadline = request.form.get("deadline", "").strip()
        try:
            target = Decimal(request.form.get("target", "")).quantize(Decimal("0.01"))
            if not name or len(name) > 55 or target <= 0 or target > Decimal("100000000"):
                raise ValueError
            if deadline:
                datetime.strptime(deadline, "%Y-%m-%d")
        except (InvalidOperation, ValueError):
            flash("Enter a goal name and a valid target amount. Deadline is optional.", "error")
            return redirect(url_for("goals"))
        goal = {"name": name, "target": float(target), "saved": 0.0, "deadline": deadline}
        goal["id"] = add_item(data, "goals", goal)
        save_data(data)
        flash("Savings goal created.", "success")
        return redirect(url_for("goals"))
    return render_template(
        "goals.html", page_title="Savings goals", active_page="goals", goals=data["goals"],
    )


@app.post("/goals/<item_id>/contribute")
def contribute_goal(item_id):
    data = get_data()
    goal = next((row for row in data["goals"] if row["id"] == item_id), None)
    if goal is None:
        abort(404)
    try:
        amount = Decimal(request.form.get("amount", "")).quantize(Decimal("0.01"))
        if amount <= 0 or amount > Decimal("100000000"):
            raise ValueError
    except (InvalidOperation, ValueError):
        flash("Enter a contribution greater than ₹0.", "error")
        return redirect(url_for("goals"))
    goal["saved"] = round(float(goal["saved"]) + float(amount), 2)
    save_data(data)
    flash("Goal contribution recorded.", "success")
    return redirect(url_for("goals"))


@app.post("/goals/<item_id>/delete")
def delete_goal(item_id):
    data = get_data()
    if not remove_item(data, "goals", item_id):
        abort(404)
    save_data(data)
    flash("Savings goal deleted.", "success")
    return redirect(url_for("goals"))


@app.get("/reports")
def reports():
    month = valid_month(request.args.get("month"))
    data = get_data()
    items = month_items(data["transactions"], month)
    summary = totals(items)
    breakdown = category_breakdown(items)
    peak = max([row["amount"] for row in breakdown] or [1])
    for row in breakdown:
        row["bar_percent"] = max(4, round(row["amount"] / peak * 100))
    return render_template(
        "reports.html", page_title="Reports", active_page="reports", month=month,
        summary=summary, breakdown=breakdown, items=sorted(items, key=lambda row: row["date"], reverse=True),
    )


@app.get("/reports/export.csv")
def export_csv():
    month = valid_month(request.args.get("month"))
    data = get_data()
    items = sorted(month_items(data["transactions"], month), key=lambda row: row["date"])
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Date", "Type", "Description", "Category", "Amount (INR)", "Notes"])
    for item in items:
        writer.writerow([item["date"], item["type"], item["description"], item["category"], item["amount"], item.get("notes", "")])
    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = f"attachment; filename=expenses-tracker-{month}.csv"
    return response


@app.errorhandler(404)
def not_found(_error):
    return render_template("not_found.html", page_title="Page not found", active_page=""), 404


if __name__ == "__main__":
    # Local development and the portable Windows build.
    port = int(os.environ.get("EXPENSES_TRACKER_PORT", "5000"))
    if os.environ.get("EXPENSES_TRACKER_NO_BROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    app.run(debug=False, host="127.0.0.1", port=port)

