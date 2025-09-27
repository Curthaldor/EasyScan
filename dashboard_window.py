"""Dashboard UI (UI-only prototype).

This window shows a clock, a "Completed Today" counter, two progress bars
(time vs quota) that visually "race", a recent activity list, and an export
button (disabled in the UI-only prototype).
"""

import tkinter as tk
from tkinter import ttk
import time
from datetime import datetime, timedelta
import config
import db


def create_dashboard_window(root):
	win = tk.Toplevel(root)
	win.title("EasyScan — Dashboard")
	# larger window for very visible display
	win.geometry("1200x900")
	# Allow the window to be resized and its children to expand
	win.rowconfigure(2, weight=1)
	win.columnconfigure(0, weight=1)

	top_frame = tk.Frame(win)
	top_frame.pack(fill='x', padx=12, pady=(12, 6))

	clock_lbl = tk.Label(top_frame, text="", font=("Segoe UI", 36))
	clock_lbl.pack(side='left')

	stats_frame = tk.Frame(top_frame)
	stats_frame.pack(side='right')
	tk.Label(stats_frame, text="Completed Today", font=("Segoe UI", 24)).pack()
	completed_lbl = tk.Label(stats_frame, text="0", font=("Segoe UI", 72, 'bold'), fg='#1B5E20')
	completed_lbl.pack()

	# Progress bars area
	bars = tk.LabelFrame(win, text="Progress", padx=10, pady=10)
	bars.pack(fill='x', padx=12, pady=8)

	# Make first column expandable so progress bars grow with the window
	bars.grid_columnconfigure(0, weight=1)
	tk.Label(bars, text="Shift Time Progress:", anchor='w', font=("Segoe UI", 20)).grid(row=0, column=0, sticky='w')
	# Use a canvas-based progress bar for reliable coloring and resizing on TVs
	class CanvasProgressBar(tk.Canvas):
		def __init__(self, parent, height=36, bg='#f0f0f0', fg='#2196F3', **kwargs):
			super().__init__(parent, height=height, bg=bg, highlightthickness=0, **kwargs)
			self._fg = fg
			self._val = 0.0
			self._height = height
			self.bind('<Configure>', self._on_resize)

		def _on_resize(self, event=None):
			self.redraw()

		def set(self, fraction: float):
			# fraction: 0.0 .. 1.0
			self._val = max(0.0, min(1.0, fraction))
			self.redraw()

		def redraw(self):
			self.delete('all')
			w = max(2, self.winfo_width())
			h = self._height
			# background track
			self.create_rectangle(0, 0, w, h, fill=self['bg'], width=0)
			# filled portion
			fill_w = int(self._val * w)
			if fill_w > 0:
				self.create_rectangle(0, 0, fill_w, h, fill=self._fg, width=0)

	# make the progress bars larger for improved legibility on big displays
	time_pb = CanvasProgressBar(bars, height=100, bg='#e6f0fb', fg='#2196F3')
	time_pb.grid(row=1, column=0, sticky='ew', pady=(6, 8))
	time_pct = tk.Label(bars, text="0%", font=("Segoe UI", 28))
	time_pct.grid(row=1, column=1, sticky='w', padx=16)

	tk.Label(bars, text="Quota Progress:", anchor='w', font=("Segoe UI", 20)).grid(row=2, column=0, sticky='w')
	quota_pb = CanvasProgressBar(bars, height=100, bg='#eaf4ea', fg='#2E7D32')
	quota_pb.grid(row=3, column=0, sticky='ew', pady=(6, 8))
	quota_pct = tk.Label(bars, text="0%", font=("Segoe UI", 28))
	quota_pct.grid(row=3, column=1, sticky='w', padx=16)

	# Main lower area: split into two columns (recent activity on left, goalposts on right)
	content_frame = tk.Frame(win)
	content_frame.pack(fill='both', expand=True, padx=12, pady=8)
	# Use grid so we can make two equal-width columns
	content_frame.rowconfigure(0, weight=1)
	content_frame.columnconfigure(0, weight=1)
	content_frame.columnconfigure(1, weight=1)

	# Recent activity (left column)
	recent_frame = tk.LabelFrame(content_frame, text="Recent Activity", padx=8, pady=8)
	recent_frame.grid(row=0, column=0, sticky='nsew', padx=(0,6))
	recent_frame.rowconfigure(0, weight=1)
	recent_frame.columnconfigure(0, weight=1)
	# larger font for readability on big displays
	recent_listbox = tk.Listbox(recent_frame, font=("Segoe UI", 28))
	recent_listbox.grid(row=0, column=0, sticky='nsew')
	rb_scroll = tk.Scrollbar(recent_frame, command=recent_listbox.yview)
	rb_scroll.grid(row=0, column=1, sticky='ns')
	recent_listbox.config(yscrollcommand=rb_scroll.set)

	# Goalposts table (right column)
	goal_frame = tk.LabelFrame(content_frame, text="Goalposts", padx=8, pady=8)
	goal_frame.grid(row=0, column=1, sticky='nsew', padx=(6,0))
	goal_frame.rowconfigure(0, weight=1)
	goal_frame.columnconfigure(0, weight=1)

	# Build a simple label-grid so we can color only the Actual and Diff cells
	# Create a scrollable canvas containing a frame with header + rows
	table_canvas = tk.Canvas(goal_frame, highlightthickness=0)
	table_canvas.grid(row=0, column=0, sticky='nsew')
	g_scroll = tk.Scrollbar(goal_frame, command=table_canvas.yview)
	g_scroll.grid(row=0, column=1, sticky='ns')
	table_canvas.config(yscrollcommand=g_scroll.set)

	table_inner = tk.Frame(table_canvas)
	# place the inner frame into the canvas and keep a reference to the window
	table_inner_id = table_canvas.create_window((0,0), window=table_inner, anchor='nw')

	# ensure the inner frame expands to the canvas width
	def _on_canvas_resize(event):
		# set inner frame width to canvas width
		table_canvas.itemconfigure(table_inner_id, width=event.width)

	table_canvas.bind('<Configure>', _on_canvas_resize)

	# header
	head_font = ("Segoe UI", 18, 'bold')
	cell_font = ("Segoe UI", 20)
	headers = ["Time", "Goal", "Total", "Diff", "Period", "Total", "Diff"]
	for c, h in enumerate(headers):
		# header cells with solid border and background, centered
		h = tk.Label(table_inner, text=h, font=head_font, borderwidth=1, relief='solid', bg='#e6e6e6', anchor='center', justify='center')
		h.grid(row=0, column=c, sticky='nsew', padx=0, pady=0)


	# derive rows from config.GOALPOSTS (label, goal)
	# Columns: Time | Goal (cumulative) | Total | Diff (Total-Goal) | Period | P-Act | Diff (P-Act - Period)
	# Period is computed as goal_i - goal_{i-1}
	prev_goal = 0
	for r_i, (label, goal_val) in enumerate(getattr(config, 'GOALPOSTS', []), start=1):
		time_val = label
		goal_text = str(goal_val)
		# compute period (units planned for this interval)
		period_val = int(goal_val) - int(prev_goal)
		prev_goal = int(goal_val)
		# initial placeholders
		total_val = ''
		diff_total_val = ''
		p_act_val = ''
		diff_period_val = ''

		# Time cell (lighter grey background than header)
		lbl_time = tk.Label(table_inner, text=time_val, font=cell_font, anchor='center', justify='center', borderwidth=1, relief='solid', bg='#f2f2f2')
		lbl_time.grid(row=r_i, column=0, sticky='nsew', padx=0, pady=0)
		# Goal cell (cumulative)
		lbl_goal = tk.Label(table_inner, text=goal_text, font=cell_font, anchor='center', justify='center', borderwidth=1, relief='solid', bg='#f2f2f2')
		lbl_goal.grid(row=r_i, column=1, sticky='nsew', padx=0, pady=0)
		# Total cell (point-in-time count)
		lbl_total = tk.Label(table_inner, text=total_val, font=cell_font, anchor='center', justify='center', bg='white', borderwidth=1, relief='solid')
		lbl_total.grid(row=r_i, column=2, sticky='nsew', padx=0, pady=0)
		# Diff total cell
		lbl_diff_total = tk.Label(table_inner, text=diff_total_val, font=cell_font, anchor='center', justify='center', bg='white', borderwidth=1, relief='solid')
		lbl_diff_total.grid(row=r_i, column=3, sticky='nsew', padx=0, pady=0)
		# Period cell (static per-interval target) - lighter grey background
		lbl_period = tk.Label(table_inner, text=str(period_val), font=cell_font, anchor='center', justify='center', bg='#f2f2f2', borderwidth=1, relief='solid')
		lbl_period.grid(row=r_i, column=4, sticky='nsew', padx=0, pady=0)
		# P-Act cell (units made during this period)
		lbl_pact = tk.Label(table_inner, text=p_act_val, font=cell_font, anchor='center', justify='center', bg='white', borderwidth=1, relief='solid')
		lbl_pact.grid(row=r_i, column=5, sticky='nsew', padx=0, pady=0)
		# Diff for period
		lbl_diff_period = tk.Label(table_inner, text=diff_period_val, font=cell_font, anchor='center', justify='center', bg='white', borderwidth=1, relief='solid')
		lbl_diff_period.grid(row=r_i, column=6, sticky='nsew', padx=0, pady=0)

	# configure column weights for the inner table (make all columns equal width)
	num_columns = 7
	for c in range(num_columns):
		# use the same 'uniform' name so columns divide available space equally
		table_inner.grid_columnconfigure(c, weight=1, uniform='goalcols')

	# make canvas scrollregion update when inner frame changes
	def _on_table_config(event):
		table_canvas.configure(scrollregion=table_canvas.bbox('all'))

	table_inner.bind('<Configure>', _on_table_config)

	# keep references to the label widgets so we can update them later
	# now 7 columns per row: time, goal, total, diff_total, period, p_act, diff_period
	_goal_widgets = []  # list of tuples (lbl_time, lbl_goal, lbl_total, lbl_diff_total, lbl_period, lbl_pact, lbl_diff_period)

	# initially populate from config and keep widget refs
	for r_i, (label, goal_val) in enumerate(getattr(config, 'GOALPOSTS', []), start=1):
		# find the widgets by grid info (they were created earlier)
		row_widgets = [
			table_inner.grid_slaves(row=r_i, column=c)[0] if table_inner.grid_slaves(row=r_i, column=c) else None
			for c in range(7)
		]
		_goal_widgets.append(tuple(row_widgets))

	# helper to update actuals/diffs based on checkpoints
	def refresh_goalposts_if_needed(force=False):
		"""Refresh the table only when today's total changes (or when forced).

		This function preserves the existing semantics:
		- Past checkpoints show frozen counts at that checkpoint's datetime (via db.get_count_up_to).
		- The next upcoming checkpoint shows the live current_total and is highlighted.
		- Future checkpoints after the next are left blank.
		"""
		now = datetime.now()

		# --- cheap early-exit based on today's count ---
		try:
			current_total = db.get_daily_count()
		except Exception:
			current_total = None

		if not hasattr(refresh_goalposts_if_needed, 'last_total'):
			refresh_goalposts_if_needed.last_total = None
		if not force and current_total == refresh_goalposts_if_needed.last_total:
			return
		refresh_goalposts_if_needed.last_total = current_total

		# --- small helpers used locally ---
		def parse_label_to_dt(label):
			"""Return a datetime for today's date and the time described by label.

			Labels expected: '9am', '1:30pm', 'Noon', or simple hour numbers. If parsing
			fails we fall back to 'now' to avoid crashing the refresh.
			"""
			try:
				lab = label.strip().lower()
				if lab == 'noon':
					hh, mm = 12, 0
				elif 'am' in lab or 'pm' in lab:
					ampm = 'pm' if 'pm' in lab else 'am'
					timepart = lab.replace('am', '').replace('pm', '')
					if ':' in timepart:
						hh, mm = map(int, timepart.split(':'))
					else:
						hh, mm = int(timepart), 0
					# normalize 12am/12pm
					if ampm == 'pm' and hh != 12:
						hh += 12
					if ampm == 'am' and hh == 12:
						hh = 0
				else:
					hh, mm = int(lab), 0
			except Exception:
				hh, mm = now.hour, now.minute
			try:
				return datetime(now.year, now.month, now.day, hh, mm)
			except Exception:
				return now

		# --- build checkpoint metadata ---
		checkpoints = []  # list of dicts: {idx, dt, goal}
		for idx, (label, goal_val) in enumerate(getattr(config, 'GOALPOSTS', [])):
			cdt = parse_label_to_dt(label)
			checkpoints.append({'idx': idx, 'dt': cdt, 'goal': goal_val})

		# find the first checkpoint after now (the "next" one)
		next_idx = None
		for cp in checkpoints:
			if cp['dt'] > now:
				next_idx = cp['idx']
				break

		# --- fetch frozen counts for past checkpoints ---
		counts_by_idx = {}
		for cp in checkpoints:
			idx = cp['idx']
			if cp['dt'] <= now:
				try:
					counts_by_idx[idx] = db.get_count_up_to(cp['dt'])
				except Exception:
					counts_by_idx[idx] = None
			else:
				counts_by_idx[idx] = None

		# --- helper to compute period target ---
		def period_target_for(idx):
			try:
				posts = getattr(config, 'GOALPOSTS', [])
				this_goal = int(posts[idx][1])
				prev_goal = int(posts[idx-1][1]) if idx-1 >= 0 else 0
				return this_goal - prev_goal
			except Exception:
				return None

		# --- update each row's widgets ---
		for cp in checkpoints:
			idx = cp['idx']
			goal_val = cp['goal']
			# grab widget tuple for this row
			try:
				row_widgets = _goal_widgets[idx]
			except Exception:
				continue
			if not row_widgets:
				continue

			lbl_total = row_widgets[2]
			lbl_diff_total = row_widgets[3]
			lbl_period = row_widgets[4]
			lbl_pact = row_widgets[5]
			lbl_diff_period = row_widgets[6]

			# future (after next) -> clear
			if next_idx is not None and idx > next_idx:
				for w in (lbl_total, lbl_diff_total, lbl_pact, lbl_diff_period):
					w.config(text='')
					w.config(bg='white')
				continue

			# next checkpoint -> show live current_total and highlight
			if next_idx is not None and idx == next_idx:
				if current_total is None:
					for w in (lbl_total, lbl_diff_total, lbl_pact, lbl_diff_period):
						w.config(text='')
						w.config(bg='white')
					continue

				# total and diff
				try:
					diff_total = int(current_total) - int(goal_val)
				except Exception:
					diff_total = None

				cell_bg = '#cfe8ff'
				lbl_total.config(text=str(current_total), bg=cell_bg)
				if diff_total is None:
					lbl_diff_total.config(text='', bg=cell_bg)
				else:
					lbl_diff_total.config(text=f"{diff_total:+d}", bg=cell_bg)

				# p-act: current minus previous checkpoint (if any)
				prev_count = counts_by_idx.get(idx-1)
				try:
					p_act = (int(current_total) - int(prev_count)) if prev_count is not None else int(current_total)
				except Exception:
					p_act = None
				lbl_pact.config(text=str(p_act) if p_act is not None else '', bg=cell_bg)

				# period diff
				period_target = period_target_for(idx)
				if p_act is None or period_target is None:
					lbl_diff_period.config(text='', bg=cell_bg)
				else:
					try:
						pdiff = int(p_act) - int(period_target)
					except Exception:
						pdiff = None
					lbl_diff_period.config(text=(f"{pdiff:+d}" if pdiff is not None else ''), bg=cell_bg)
				continue

			# past checkpoint -> use frozen count
			count_up_to = counts_by_idx.get(idx)
			if count_up_to is None:
				for w in (lbl_total, lbl_diff_total, lbl_pact, lbl_diff_period):
					w.config(text='')
					w.config(bg='white')
				continue

			# total/diff coloring (green if >=0 else red)
			try:
				diff_total = int(count_up_to) - int(goal_val)
			except Exception:
				diff_total = None

			lbl_total.config(text=str(count_up_to))
			if diff_total is None:
				lbl_diff_total.config(text='')
				lbl_total.config(bg='white')
				lbl_diff_total.config(bg='white')
			else:
				lbl_diff_total.config(text=f"{diff_total:+d}")
				cell_bg = '#dff0d8' if diff_total >= 0 else '#f8d7da'
				lbl_total.config(bg=cell_bg)
				lbl_diff_total.config(bg=cell_bg)

			# p-act and period diff
			prev_count = counts_by_idx.get(idx-1)
			try:
				p_act = (int(count_up_to) - int(prev_count)) if prev_count is not None else int(count_up_to)
			except Exception:
				p_act = None
			lbl_pact.config(text=str(p_act) if p_act is not None else '', bg=(cell_bg if p_act is not None else 'white'))

			period_target = period_target_for(idx)
			if p_act is None or period_target is None:
				lbl_diff_period.config(text='', bg='white')
			else:
				try:
					pdiff = int(p_act) - int(period_target)
				except Exception:
					pdiff = None
				lbl_diff_period.config(text=(f"{pdiff:+d}" if pdiff is not None else ''), bg=cell_bg)



	export_btn = tk.Button(win, text='Export (CSV/XLSX)', state='disabled', font=("Segoe UI", 18))
	export_btn.pack(pady=16)

	# recent rows will be loaded from the DB on update

	# Update loop for clock and time-progress; quota is a static demo value
	def update():
		now = datetime.now()
		clock_lbl.config(text=now.strftime('%Y-%m-%d %H:%M:%S'))

		# compute shift time progress using config.SHIFT_START / SHIFT_END
		try:
			sh, sm = map(int, config.SHIFT_START.split(':'))
			eh, em = map(int, config.SHIFT_END.split(':'))
			shift_start = datetime(now.year, now.month, now.day, sh, sm)
			shift_end = datetime(now.year, now.month, now.day, eh, em)
			if shift_end <= shift_start:
				shift_end += timedelta(days=1)
			total = (shift_end - shift_start).total_seconds()
			elapsed = (now - shift_start).total_seconds()
			pct = max(0.0, min(1.0, elapsed/total if total > 0 else 1.0))
		except Exception:
			pct = 0.0

		# update canvas-based bars
		time_pb.set(pct)
		time_pct.config(text=f"{int(pct*100)}%")

		# get completed count from DB
		try:
			completed = db.get_daily_count()
		except Exception:
			completed = 0
		# quota target
		quota_target = db.get_quota() or config.DAILY_QUOTA
		quota_demo = (completed / quota_target) if quota_target and quota_target > 0 else 0.0
		quota_pb.set(quota_demo)
		quota_pct.config(text=f"{int(quota_demo*100)}%")
		completed_lbl.config(text=str(completed))

		# refresh recent activity list
		try:
			recent_listbox.delete(0, tk.END)
			# show only today's submission activity
			rows = db.get_recent_submissions(20, date_filter=datetime.now().date())
			for ts, count in rows:
				recent_listbox.insert(tk.END, f"{ts}   |   {count} units")
		except Exception:
			pass

		# refresh goalposts only when needed (or at first run)
		try:
			refresh_goalposts_if_needed()
		except Exception:
			pass

		win.after(1000, update)

	update()

	return win
