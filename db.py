"""Database helpers for EasyScan.

This module provides a small, safe wrapper around SQLite for the prototype:
- init_db(db_path)
- insert_scan(employee_id, unit_id, timestamp)
- get_daily_count(date)
- get_recent(limit)
- export_range(start_date, end_date, filename)
- set_quota(date, target) / get_quota(date)

The functions open their own connections (lightweight). WAL mode is enabled to
improve concurrent read/write behavior.
"""

import sqlite3
import os
import time
from datetime import datetime, date
from typing import List, Tuple, Optional


DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), 'data', 'assembly.db')


def _connect(db_path: Optional[str] = None):
	if db_path is None:
		db_path = DEFAULT_DB_PATH
	os.makedirs(os.path.dirname(db_path), exist_ok=True)
	conn = sqlite3.connect(db_path, timeout=10, detect_types=sqlite3.PARSE_DECLTYPES)
	conn.row_factory = sqlite3.Row
	return conn


def _retry(fn, *args, retries=5, backoff=0.05, **kwargs):
	last = None
	for i in range(retries):
		try:
			return fn(*args, **kwargs)
		except sqlite3.OperationalError as e:
			last = e
			time.sleep(backoff * (1 + i))
	raise last


def init_db(db_path: Optional[str] = None):
	"""Create database and tables if they do not exist."""
	conn = _connect(db_path)
	try:
		cur = conn.cursor()
		# enable WAL for better concurrency
		cur.execute('PRAGMA journal_mode=WAL;')

		# scans table (with optional submission_id FK)
		cur.execute(
			"""
		CREATE TABLE IF NOT EXISTS scans (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			employee_id TEXT NOT NULL,
			unit_id TEXT NOT NULL,
			timestamp TEXT NOT NULL,
			submission_id INTEGER NULL,
			is_deleted INTEGER DEFAULT 0,
			deleted_at TEXT NULL,
			deleted_by TEXT NULL
		)
		"""
		)

		# submissions table groups a batch of scanned UIDs (one submit event)
		cur.execute(
			"""
		CREATE TABLE IF NOT EXISTS submissions (
			id INTEGER PRIMARY KEY AUTOINCREMENT,
			employee_id TEXT,
			timestamp TEXT NOT NULL
		)
		"""
		)

		# quotas table
		cur.execute(
			"""
		CREATE TABLE IF NOT EXISTS quotas (
			date TEXT PRIMARY KEY,
			target INTEGER NOT NULL
		)
		"""
		)

		cur.execute("CREATE INDEX IF NOT EXISTS idx_scans_timestamp ON scans(timestamp);")
		cur.execute("CREATE INDEX IF NOT EXISTS idx_scans_unit_id ON scans(unit_id);")
		conn.commit()
	finally:
		conn.close()


def insert_submission(employee_id: Optional[str], unit_ids: List[str], timestamp: Optional[datetime] = None, db_path: Optional[str] = None) -> int:
	"""Insert a submission row and its related scans.

	Returns the submission id.
	"""
	if timestamp is None:
		timestamp = datetime.now()
	ts = timestamp.strftime('%Y-%m-%d %H:%M:%S')

	def _do():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			cur.execute("INSERT INTO submissions (employee_id, timestamp) VALUES (?, ?)", (employee_id, ts))
			sub_id = cur.lastrowid
			# insert scans with submission_id
			for uid in unit_ids:
				cur.execute("INSERT INTO scans (employee_id, unit_id, timestamp, submission_id) VALUES (?, ?, ?, ?)", (employee_id or '', uid, ts, sub_id))
			conn.commit()
			return sub_id
		finally:
			conn.close()

	return _retry(_do)


def get_recent_submissions(limit: int = 10, db_path: Optional[str] = None, date_filter: Optional[date] = None) -> List[Tuple[str, int]]:
	"""Return recent submission events as (timestamp, unit_count), most recent first.

	If date_filter is provided (a date object), counts will include only non-deleted
	scans whose date(timestamp) equals that date. When date_filter is None the
	previous behavior is preserved.
	"""
	def _q():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			if date_filter is None:
				cur.execute(
					"""
				SELECT s.timestamp AS ts, COUNT(sc.id) as cnt
				FROM submissions s
				LEFT JOIN scans sc ON sc.submission_id = s.id AND sc.is_deleted = 0
				GROUP BY s.id
				ORDER BY s.timestamp DESC
				LIMIT ?
				""",
					(limit,)
				)
			else:
				ds = date_filter.strftime('%Y-%m-%d')
				cur.execute(
					"""
				SELECT s.timestamp AS ts, COUNT(sc.id) as cnt
				FROM submissions s
				LEFT JOIN scans sc ON sc.submission_id = s.id AND sc.is_deleted = 0 AND date(sc.timestamp) = ?
				GROUP BY s.id
				HAVING cnt > 0
				ORDER BY s.timestamp DESC
				LIMIT ?
				""",
					(ds, limit),
				)
			rows = cur.fetchall()
			return [(r['ts'], int(r['cnt'])) for r in rows]
		finally:
			conn.close()

	return _retry(_q)


def insert_scan(employee_id: str, unit_id: str, timestamp: Optional[datetime] = None, db_path: Optional[str] = None) -> int:
	"""Insert a scan row. Timestamp may be provided or will default to now.

	Returns the new row id.
	"""
	if timestamp is None:
		timestamp = datetime.now()
	ts = timestamp.strftime('%Y-%m-%d %H:%M:%S')

	def _do_insert():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			cur.execute("INSERT INTO scans (employee_id, unit_id, timestamp) VALUES (?, ?, ?)", (employee_id, unit_id, ts))
			conn.commit()
			return cur.lastrowid
		finally:
			conn.close()

	return _retry(_do_insert)


def get_daily_count(target_date: Optional[date] = None, db_path: Optional[str] = None) -> int:
	"""Return count of scans where date(timestamp) == target_date (local date).

	If target_date is None, uses today.
	"""
	if target_date is None:
		target_date = date.today()
	ds = target_date.strftime('%Y-%m-%d')

	def _q():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			cur.execute("SELECT COUNT(*) as c FROM scans WHERE date(timestamp)=? AND is_deleted = 0", (ds,))
			row = cur.fetchone()
			return int(row['c']) if row is not None else 0
		finally:
			conn.close()

	return _retry(_q)


def get_recent(limit: int = 10, db_path: Optional[str] = None) -> List[Tuple[str, str, str]]:
	"""Return recent scans as list of tuples (timestamp, unit_id, employee_id).
	Most recent first.
	"""
	def _q():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			# Only return non-deleted scans
			cur.execute("SELECT timestamp, unit_id, employee_id FROM scans WHERE is_deleted = 0 ORDER BY timestamp DESC LIMIT ?", (limit,))
			rows = cur.fetchall()
			return [(r['timestamp'], r['unit_id'], r['employee_id']) for r in rows]
		finally:
			conn.close()

	return _retry(_q)


def unit_exists(unit_id: str, db_path: Optional[str] = None) -> bool:
	"""Return True if a scan with the given unit_id already exists."""
	def _q():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			# Only consider non-deleted scans as existing
			cur.execute("SELECT 1 FROM scans WHERE unit_id = ? AND is_deleted = 0 LIMIT 1", (unit_id,))
			row = cur.fetchone()
			return row is not None
		finally:
			conn.close()

	return _retry(_q)


def export_range(start_date: date, end_date: date, filename: str, db_path: Optional[str] = None) -> str:
	"""Export rows between start_date and end_date (inclusive) to a CSV file.

	Returns the filename written.
	"""
	import csv

	sd = start_date.strftime('%Y-%m-%d')
	ed = end_date.strftime('%Y-%m-%d')

	conn = _connect(db_path)
	try:
		cur = conn.cursor()
		# Export only non-deleted scans by default
		cur.execute("SELECT id, employee_id, unit_id, timestamp FROM scans WHERE date(timestamp) BETWEEN ? AND ? AND is_deleted = 0 ORDER BY timestamp", (sd, ed))
		rows = cur.fetchall()
		with open(filename, 'w', newline='', encoding='utf-8') as f:
			w = csv.writer(f)
			w.writerow(['id', 'employee_id', 'unit_id', 'timestamp'])
			for r in rows:
				w.writerow([r['id'], r['employee_id'], r['unit_id'], r['timestamp']])
	finally:
		conn.close()

	return filename


def set_quota(target_date: date, target: int, db_path: Optional[str] = None):
	ds = target_date.strftime('%Y-%m-%d')

	def _do():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			cur.execute("INSERT OR REPLACE INTO quotas (date, target) VALUES (?, ?)", (ds, target))
			conn.commit()
		finally:
			conn.close()

	return _retry(_do)


def get_quota(target_date: Optional[date] = None, db_path: Optional[str] = None) -> Optional[int]:
	if target_date is None:
		target_date = date.today()
	ds = target_date.strftime('%Y-%m-%d')

	def _q():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			cur.execute("SELECT target FROM quotas WHERE date = ?", (ds,))
			row = cur.fetchone()
			return int(row['target']) if row else None
		finally:
			conn.close()

	return _retry(_q)


def get_count_up_to(target_dt: datetime, db_path: Optional[str] = None) -> int:
	"""Return count of non-deleted scans whose timestamp <= target_dt."""
	ts = target_dt.strftime('%Y-%m-%d %H:%M:%S')

	def _q():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			cur.execute("SELECT COUNT(*) as c FROM scans WHERE timestamp <= ? AND is_deleted = 0", (ts,))
			row = cur.fetchone()
			return int(row['c']) if row is not None else 0
		finally:
			conn.close()

	return _retry(_q)


def mark_scans_deleted(unit_ids: List[str], deleted_by: Optional[str] = None, timestamp: Optional[datetime] = None, db_path: Optional[str] = None):
	"""Soft-delete the scans with the given unit_ids. Sets is_deleted=1, deleted_at, deleted_by.

	Performs the updates in a single transaction.
	"""
	if timestamp is None:
		timestamp = datetime.now()
	ts = timestamp.strftime('%Y-%m-%d %H:%M:%S')

	def _do():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			for uid in unit_ids:
				cur.execute("UPDATE scans SET is_deleted = 1, deleted_at = ?, deleted_by = ? WHERE unit_id = ?", (ts, deleted_by or '', uid))
			conn.commit()
		finally:
			conn.close()

	return _retry(_do)


def restore_scans(unit_ids: List[str], db_path: Optional[str] = None):
	"""Restore previously soft-deleted scans (set is_deleted=0 and clear deleted metadata)."""

	def _do():
		conn = _connect(db_path)
		try:
			cur = conn.cursor()
			for uid in unit_ids:
				cur.execute("UPDATE scans SET is_deleted = 0, deleted_at = NULL, deleted_by = NULL WHERE unit_id = ?", (uid,))
			conn.commit()
		finally:
			conn.close()

	return _retry(_do)

