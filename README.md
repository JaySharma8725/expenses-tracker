# Expenses Tracker

A personal expense tracking web app for recording income and expenses, planning monthly budgets, setting savings goals, and reviewing spending trends.

GitHub stores the source code but does not run this Flask app when the repository link is opened. Download the Windows executable below to run it on a computer. A live browser demo would require separate web hosting.

## What it includes

- Monthly dashboard with income, expenses, balance, savings rate, category totals, recent activity, and a six-month comparison.
- Create, edit, search, filter, and delete income and expense entries.
- Monthly category budgets with near-limit and over-budget indicators.
- Savings goals with targets, deadlines, progress, and contributions.
- Monthly reports and CSV export.
- Responsive pages built with HTML and CSS. Forms send data to Python; the project has no JavaScript.
- Fictional demo records on first launch. Updates are saved in a JSON file.

## Technology

- Python 3
- Flask for page routes and form handling
- HTML templates and CSS
- Python's built-in `json` and `csv` modules for data and export

This version does not need MySQL or SQLite. Data is stored in `instance/tracker_data.json` when the app first runs. Keep that file private if you replace the fictional sample data with real information.

## Run on Windows

Download [Expenses_Tracker.exe](https://github.com/JaySharma8725/expenses-tracker/raw/refs/heads/main/Expenses_Tracker.exe), then double-click it on 64-bit Windows. The app opens in your browser at `http://127.0.0.1:5000`. Leave its console window open while using it; press Ctrl+C there to stop.

The executable bundles Python, Flask and the app's templates and styles. It is built for 64-bit Windows and does not need Python or an internet connection on the computer running it. It saves the JSON data in an `instance` folder beside the executable, so keep this folder on a writable USB drive. The folder includes fictional sample records.

## Use from a USB drive

For the complete project folder, choose **Code → Download ZIP** on GitHub and extract the archive. Copy the extracted folder to the USB drive, then double-click `Expenses_Tracker.exe` on 64-bit Windows. The executable does not need Python, internet, or a `.venv` folder; it creates an `instance` folder beside itself for app data.

## Run from source or rebuild the Windows executable

To run from source, install Python 3, open PowerShell in this folder, and run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

To rebuild the standalone Windows executable from source, install the build requirements and run `BUILD_WINDOWS_EXE.bat`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

The build packages `templates` and `static` with Python and Flask into `Expenses_Tracker.exe`.

## Run the feature checks

If Python and Flask are installed, run this from PowerShell in the project folder:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Simple calculation rules

- Monthly balance = income − expenses.
- Savings rate = (income − expenses) ÷ income × 100, when income is greater than zero.
- Budget use = category expenses ÷ category budget × 100.
- Current-month estimate = expenses so far ÷ elapsed days × total days in the month.

The estimate is a simple projection from entered records, not a prediction.

## Demo data and privacy

The initial entries are fictional and are labeled as sample data. This is an academic demonstration app with no login; anyone with access to a hosted instance can view or change its shared records. Do not enter real financial or banking information.

