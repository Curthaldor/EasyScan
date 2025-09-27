"""EasyScan launcher - opens the Scanner or Dashboard UI (UI-only demo).

Run this file to open a small launcher that can open the Scanner and Dashboard
windows. These windows are UI-only; no database or export functionality is
implemented in this prototype.
"""

import tkinter as tk

from scanner_window import create_scanner_window
from dashboard_window import create_dashboard_window
import db


def ensure_db():
    db.init_db()


def main():
    root = tk.Tk()
    root.title("EasyScan Launcher")
    root.geometry("420x220")

    title = tk.Label(root, text="EasyScan", font=("Segoe UI", 20))
    title.pack(pady=(18, 6))

    hint = tk.Label(root, text="UI-only demo — open the Scanner or Dashboard to preview interfaces.", font=("Segoe UI", 9))
    hint.pack(pady=(0, 12))

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=6)

    open_scanner = tk.Button(btn_frame, text="Open Scanner", width=16, command=lambda: create_scanner_window(root))
    open_scanner.grid(row=0, column=0, padx=10, pady=6)

    open_dashboard = tk.Button(btn_frame, text="Open Dashboard", width=16, command=lambda: create_dashboard_window(root))
    open_dashboard.grid(row=0, column=1, padx=10, pady=6)

    quit_btn = tk.Button(root, text="Quit", width=10, command=root.destroy)
    quit_btn.pack(pady=(12, 6))

    root.mainloop()


if __name__ == "__main__":
    ensure_db()
    main()
