from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = BASE_DIR / "reports"
SQL_DIR = BASE_DIR / "sql"

RAW_FILES = {
    "orders": DATA_DIR / "orders.csv",
    "customers": DATA_DIR / "customers.csv",
    "riders": DATA_DIR / "riders.csv",
    "stores": DATA_DIR / "stores.csv",
    "experiment_assignment": DATA_DIR / "experiment_assignment.csv",
    "cost_rider_by_hour": DATA_DIR / "cost_rider_by_hour.csv",
    "cost_sheet": DATA_DIR / "cost_sheet.json",
}

LAUNCH_DATE_IST = "2026-09-28 00:00:00+05:30"
CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
