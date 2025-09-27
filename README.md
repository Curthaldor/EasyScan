EasyScan
========

A small desktop prototype that tracks scanned units and shows a dashboard of progress vs configured goalposts.

What it is
----------
- Tkinter-based desktop UI (scanner window + dashboard).
- SQLite backend (lightweight file under data/assembly.db by default).
- Configurable goalposts provided in `config.py` (used to render the dashboard table).
- Small, explicit DB helpers in `db.py` (insert/get counts/export CSV, soft-delete support).

Key features
------------
- Scanner UI for entering employee id and unit ids, batch submit, and soft-delete mode.
- Dashboard UI with clock, shift and quota progress bars, recent activity list, and a Goalposts table.
- Goalposts table displays cumulative and period-level targets and actuals. Past checkpoints are frozen to point-in-time counts; the next upcoming checkpoint shows live totals.
- CSV export helper: `db.export_range(start_date, end_date, filename)` (there's no built-in XLSX exporter by default).

Requirements
------------
- Python 3.8+ (Tkinter is required and included with most CPython installs).
- No external libraries are required for the default behavior.
- Optional: if you add XLSX/export features later you may need `pandas` and `openpyxl` or `xlsxwriter`.

Quick start (Windows / PowerShell)
---------------------------------
Open PowerShell and run from the project root (this repository root is assumed):

# create a virtual env (optional)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Run the app
python main.py

This starts the Tkinter application and opens the dashboard and scanner windows (the exact behavior depends on `main.py`).

Exporting data (CSV)
--------------------
A helper function exists in `db.py`:

- db.export_range(start_date: datetime.date, end_date: datetime.date, filename: str) -> str

Example one-liner to export today's rows to C:\temp\export.csv (PowerShell):

python -c "import importlib, sys, datetime; sys.path.insert(0, r'C:\Users\PD_US-MBT01\Desktop\EasyScan'); db = importlib.import_module('db'); db.export_range(datetime.date.today(), datetime.date.today(), r'C:\temp\export.csv')"

Notes and implementation details
-------------------------------
- Database file: by default the DB is located at `data/assembly.db` relative to the project root. The DB helpers create the directory if missing.
- Soft-delete: scans have `is_deleted` + `deleted_at`/`deleted_by`. Most queries (including exports) exclude deleted rows by default.
- The Dashboard calls `db.get_daily_count()` and `db.get_count_up_to(datetime)` to compute live and frozen totals for goalpost rows.
- The export button in the dashboard UI is currently disabled in the prototype. The `export_range` function is implemented but not wired to the UI.

Developer notes & suggested next steps
-------------------------------------
Small, low-risk improvements to consider:
- Extract the dashboard checkpoint computation into a `DashboardModel` (pure logic) and keep `dashboard_window.py` only for rendering. This makes the logic unit-testable.
- Move custom widgets (e.g., CanvasProgressBar) to `widgets/` for reuse.
- Add a small CLI script `scripts/export_range_cli.py` (argparse) so CSV exports can be run from the command line without hand-written one-liners.
- Optionally add XLSX export support behind a guarded import (pandas/openpyxl) or implement XLSX using `openpyxl` directly.
- Add tests (pytest) for the time-label parsing and checkpoint calculations.

Where to look in the code
-------------------------
- `main.py` — app entry / window orchestration
- `scanner_window.py` — scanner UI and submit flow
- `dashboard_window.py` — dashboard UI and periodic refresh loop
- `db.py` — database helpers (inserts, counts, export_range)
- `config.py` — constants and `GOALPOSTS` definitions

License
-------
This prototype contains no license header. Add a LICENSE file if you plan to distribute.

Contact / Contributing
----------------------
If you want me to wire the export button, add an XLSX exporter, or implement the DashboardModel refactor, tell me which piece to do next and I'll implement it with tests and a quick smoke test.
# EasyScan

Small desktop app to scan assembled units (UIDs) under an employee ID (EID) and display a live dashboard of completed units and progress vs quota.

See `DESIGN.md` for details.
