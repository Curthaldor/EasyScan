"""Scanner UI (UI-only prototype).

This module exposes `create_scanner_window(root)` which opens a Toplevel window
that demonstrates the EID prompt (masked), UID entry, queued UID list and basic
controls. No database or persistence is performed in this prototype.
"""

import tkinter as tk
from tkinter import messagebox
import db
import config
from datetime import datetime


def create_scanner_window(root):
	win = tk.Toplevel(root)
	win.title("EasyScan — Scanner")
	win.geometry("640x420")

	# EID entry
	eid_frame = tk.Frame(win)
	eid_frame.pack(fill='x', padx=12, pady=(12, 6))
	# allow a spacer column so items can be right-aligned (use column 3 as the spacer)
	eid_frame.grid_columnconfigure(3, weight=1)

	tk.Label(eid_frame, text="Employee EID:", width=14, anchor='w').grid(row=0, column=0)
	eid_entry = tk.Entry(eid_frame, show='*', width=20)
	eid_entry.grid(row=0, column=1, sticky='w')

	# When EID box has focus, Enter or Tab should move focus to the UID entry
	def _focus_uid(event=None):
		try:
			uid_entry.focus_set()
		except Exception:
			pass
		# prevent default tab behavior (which may also move focus) to ensure consistent handling
		return 'break'

	# EID error label (hidden by default). Shown when Submit is clicked and EID invalid.
	eid_err = tk.Label(eid_frame, text="Invalid EID", fg='red', font=("Segoe UI", 9))
	# place the error label immediately to the right of the EID entry
	eid_err.grid(row=0, column=2, sticky='w', padx=(8,0))
	eid_err.grid_remove()

	# Remove mode checkbox (top-right)
	remove_var = tk.BooleanVar(value=False)
	remove_cb = tk.Checkbutton(eid_frame, text='Remove mode', variable=remove_var)
	# place in column 4 and stick to the east so it appears right-aligned
	remove_cb.grid(row=0, column=4, padx=(8,0), sticky='e')

	# UID input
	uid_frame = tk.Frame(win)
	uid_frame.pack(fill='x', padx=12, pady=(6, 6))

	tk.Label(uid_frame, text="Scan / Type UID:", width=14, anchor='w').grid(row=0, column=0)
	uid_entry = tk.Entry(uid_frame, width=40)
	uid_entry.grid(row=0, column=1, sticky='w')

	# Bind keys on EID entry to move focus to UID
	eid_entry.bind('<Return>', _focus_uid)
	eid_entry.bind('<Tab>', _focus_uid)

	# When UID has focus, Shift-Tab should move focus back to EID
	def _focus_eid(event=None):
		try:
			eid_entry.focus_set()
		except Exception:
			pass
		return 'break'

	uid_entry.bind('<Shift-Tab>', _focus_eid)
	add_btn = tk.Button(uid_frame, text="Add", width=10)
	add_btn.grid(row=0, column=2, padx=8)
	# duplicate indicator (hidden by default)
	dup_lbl = tk.Label(uid_frame, text="Duplicate UID cannot be added.", fg='red', font=("Segoe UI", 9))
	dup_lbl.grid(row=0, column=3, padx=(6,0))
	dup_lbl.grid_remove()
	# not-found indicator for remove-mode
	nf_lbl = tk.Label(uid_frame, text="UID not found in DB.", fg='red', font=("Segoe UI", 9))
	nf_lbl.grid(row=0, column=5, padx=(6,0))
	nf_lbl.grid_remove()

	# Queued UID list
	list_frame = tk.LabelFrame(win, text="Queued UIDs", padx=8, pady=8)
	list_frame.pack(fill='both', expand=True, padx=12, pady=8)

	uid_listbox = tk.Listbox(list_frame, height=12)
	uid_listbox.pack(side='left', fill='both', expand=True)
	scrollbar = tk.Scrollbar(list_frame, command=uid_listbox.yview)
	scrollbar.pack(side='left', fill='y')
	uid_listbox.config(yscrollcommand=scrollbar.set)

	# Controls
	ctrl_frame = tk.Frame(win)
	ctrl_frame.pack(fill='x', padx=12, pady=8)

	remove_btn = tk.Button(ctrl_frame, text="Remove Selected")
	remove_btn.pack(side='left')
	clear_btn = tk.Button(ctrl_frame, text="Clear All")
	clear_btn.pack(side='left', padx=8)
	# inline warning label for empty queue (initially hidden)
	warn_lbl = tk.Label(ctrl_frame, text="No UIDs queued to submit.", fg='red', font=("Segoe UI", 9))
	# submit button (pack first so warn_lbl packs to its left when shown)
	submit_btn = tk.Button(ctrl_frame, text="Submit", bg='#2E7D32', fg='white', width=12)
	submit_btn.pack(side='right')

	# Helper functions (UI-only)
	def add_uid(event=None):
		uid = uid_entry.get().strip()
		if not uid:
			return
		# check DB depending on remove-mode
		if remove_var.get():
			# in remove mode, uid must exist (non-deleted)
			try:
				if not db.unit_exists(uid):
					# show not-found indicator
					nf_lbl.grid()
					uid_entry.delete(0, tk.END)
					uid_entry.focus_set()
					return
			except Exception:
				print('Warning: DB check failed; adding to remove queue anyway')
			# success: hide not-found if visible
			if nf_lbl.winfo_ismapped():
				nf_lbl.grid_remove()
			uid_listbox.insert(tk.END, uid)
			uid_entry.delete(0, tk.END)
			# hide empty-queue warning if present
			try:
				if warn_lbl.winfo_ismapped():
					warn_lbl.pack_forget()
			except Exception:
				pass
		else:
			# normal add mode: check duplicates
			try:
				if db.unit_exists(uid):
					dup_lbl.grid()
					uid_entry.delete(0, tk.END)
					uid_entry.focus_set()
					return
			except Exception:
				print('Warning: DB check failed; adding anyway')
			# success path: hide duplicate label if visible
			if dup_lbl.winfo_ismapped():
				dup_lbl.grid_remove()
			uid_listbox.insert(tk.END, uid)
			uid_entry.delete(0, tk.END)

	def remove_selected():
		sel = uid_listbox.curselection()
		for i in reversed(sel):
			uid_listbox.delete(i)

	def clear_all():
		uid_listbox.delete(0, tk.END)

	def submit():
		# Flattened submit flow with small helpers and early returns
		eid = eid_entry.get().strip()
		if not eid or eid not in config.VALID_EIDS:
			# invalid EID
			eid_err.grid()
			eid_entry.focus_set()
			return
		# hide any previous error
		eid_err.grid_remove()

		# gather queued UIDs
		unit_ids = list(uid_listbox.get(0, tk.END))
		cnt = len(unit_ids)
		if cnt == 0:
			warn_lbl.pack(side='right', padx=(0,8))
			return

		# helper to close window quietly
		def _close():
			try:
				win.destroy()
			except Exception:
				pass

		# Remove path
		if remove_var.get():
			if not messagebox.askyesno("Confirm Remove", f"Soft-delete (remove) {cnt} UIDs? This will mark them deleted in the DB and allow re-adding later."):
				return
			try:
				db.mark_scans_deleted(unit_ids, deleted_by=eid)
				messagebox.showinfo("Remove", f"Soft-deleted {cnt} UIDs.")
				_close()
				return
			except Exception as e:
				messagebox.showerror("Remove", f"Failed to remove: {e}")
				print('remove error', e)
				return

		# Normal submit path
		try:
			sub_id = db.insert_submission(eid or "(no EID entered)", unit_ids)
			messagebox.showinfo("Submit", f"Submitted {cnt} UIDs (submission id {sub_id}).")
			_close()
			return
		except Exception as e:
			messagebox.showerror("Submit", f"Failed to submit: {e}")
			print('submit error', e)
			# keep window open so operator can retry or correct

	# Bind UI events
	add_btn.config(command=add_uid)
	uid_entry.bind('<Return>', add_uid)
	remove_btn.config(command=remove_selected)
	clear_btn.config(command=clear_all)
	submit_btn.config(command=submit)

	# reset UI to a clean state so the window is fresh whenever opened
	def reset_ui():
		# clear eid entry
		try:
			eid_entry.delete(0, tk.END)
		except Exception:
			pass
		# hide inline error and warnings
		try:
			if eid_err.winfo_ismapped():
				eid_err.grid_remove()
			if dup_lbl.winfo_ismapped():
				dup_lbl.grid_remove()
			if nf_lbl.winfo_ismapped():
				nf_lbl.grid_remove()
			# hide empty-queue warn (pack)
			warn_lbl.pack_forget()
		except Exception:
			pass
		# clear queued uids and reset remove mode
		try:
			uid_listbox.delete(0, tk.END)
		except Exception:
			pass
		remove_var.set(False)

	# ensure a fresh UI on open
	reset_ui()

	# initial focus to EID
	eid_entry.focus_set()

	return win
