# Configuration: shift times, default quota, poll interval
# Example values (edit as needed):
SHIFT_START = "08:00"  # HH:MM
SHIFT_END = "16:00"    # HH:MM
DAILY_QUOTA = 80
POLL_INTERVAL_SECONDS = 2

# List of valid employee IDs (EIDs). The scanner UI can validate entered EIDs
# against this list. Keep as strings to preserve leading zeros if needed.
VALID_EIDS = ["100", "200", "300"]

# Goalpost checkpoints for the dashboard goalpost table.
# Each entry is (label, goal_integer). Edit these to change displayed checkpoints.
# Labels are used for display; goals are integers (units).
GOALPOSTS = [
	("10am", 20),
	("12pm", 40),
	("2:30pm", 60),
	("4:30pm", 80),
]
