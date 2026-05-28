"""
================================================================
  SWING AGENT SCHEDULER SERVICE
  Ye file background mein chalti hai aur sahi time pe
  swing_complete.py ko run karti hai
  
  Run: python scheduler_service.py
  Band karne ke liye: Ctrl+C
================================================================
"""
import subprocess
import sys
import os
import time
import json
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[
        logging.FileHandler("scheduler.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# Folder jahan swing_complete.py hai
AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON    = sys.executable
AGENT     = os.path.join(AGENT_DIR, "swing_complete.py")
DONE_FILE = os.path.join(AGENT_DIR, "done_today.json")

# ── Schedule ────────────────────────────────────────────────────
SCHEDULE = {
    # 9:00 AM — Full Morning Report
    "09:00": ("full",          "Full Morning Report"),

    # 9:15 AM — First alerts check + Gap alerts
    "09:15": ("alerts",        "Alerts Check"),

    # 9:30 AM — Intraday Pick #1 + Alerts
    "09:30": ("intraday30",    "Intraday Pick 9:30"),
    "09:45": ("alerts",        "Alerts Check"),

    # 10:00 AM — Intraday Pick #2 + Alerts
    "10:00": ("intraday30",    "Intraday Pick 10:00"),
    "10:15": ("alerts",        "Alerts Check"),

    # 10:30 AM — Intraday Pick #3 + Alerts
    "10:30": ("intraday30",    "Intraday Pick 10:30"),
    "10:45": ("alerts",        "Alerts Check"),

    # 11:00 AM — Last Intraday Pick + Alerts
    "11:00": ("intraday30",    "Last Intraday Pick"),
    "11:15": ("alerts",        "Alerts Check"),

    # 11:30 AM onwards — Hourly updates + Alerts every 30 min
    "11:30": ("hourly",        "Hourly Update"),
    "11:45": ("alerts",        "Alerts Check"),
    "12:00": ("alerts",        "Alerts Check"),
    "12:15": ("alerts",        "Alerts Check"),
    "12:30": ("hourly",        "Hourly Update"),
    "12:45": ("alerts",        "Alerts Check"),
    "13:00": ("hourly",        "Hourly Update"),
    "13:15": ("alerts",        "Alerts Check"),
    "13:30": ("hourly",        "Hourly Update"),
    "13:45": ("alerts",        "Alerts Check"),
    "14:00": ("alerts",        "Alerts Check"),
    "14:15": ("alerts",        "Alerts Check"),
    "14:30": ("hourly",        "Hourly Update"),
    "14:45": ("alerts",        "Alerts Check"),

    # Closing sequence
    "15:00": ("intraday_exit", "Intraday Exit Alert"),
    "15:15": ("preclose",      "Pre-Close Alert"),
    "15:30": ("evening",       "Evening Summary"),
}

# Market days
MARKET_DAYS = [0, 1, 2, 3, 4]  # Monday=0 to Friday=4


def load_done():
    """Load today's done tasks."""
    try:
        if os.path.exists(DONE_FILE):
            with open(DONE_FILE, "r") as f:
                data = json.load(f)
            # Reset if different day
            if data.get("date") != datetime.now().strftime("%Y-%m-%d"):
                return {}
            return data.get("done", {})
    except:
        pass
    return {}


def save_done(done_dict):
    """Save completed tasks for today."""
    try:
        with open(DONE_FILE, "w") as f:
            json.dump({
                "date": datetime.now().strftime("%Y-%m-%d"),
                "done": done_dict
            }, f)
    except:
        pass


def run_task(mode, label):
    """Run a specific task."""
    arg_map = {
        "full":          "--now",
        "intraday":      "--intraday",
        "intraday30":    "--intraday30",
        "hourly":        "--hourly",
        "preclose":      "--preclose",
        "evening":       "--evening",
        "intraday_exit": "--intraday_exit",
        "alerts":        "--alerts",
    }
    arg = arg_map.get(mode, f"--{mode}")
    log.info(f"Running: {label} ({arg})")

    try:
        result = subprocess.run(
            [PYTHON, AGENT, arg],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
            cwd=AGENT_DIR
        )
        if result.returncode == 0:
            log.info(f"Done: {label}")
            return True
        else:
            err = (result.stderr or result.stdout or "unknown")[-200:]
            log.error(f"Failed {label}: {err}")
            return False
    except subprocess.TimeoutExpired:
        log.error(f"Timeout: {label}")
        return False
    except Exception as e:
        log.error(f"Error {label}: {e}")
        return False


def main():
    log.info("="*50)
    log.info("SWING AGENT SCHEDULER STARTED")
    log.info(f"Agent: {AGENT}")
    log.info(f"Schedule: {list(SCHEDULE.keys())}")
    log.info("="*50)

    done_tasks = load_done()

    while True:
        now     = datetime.now()
        weekday = now.weekday()
        today   = now.strftime("%Y-%m-%d")

        # Only run on market days (Mon-Fri)
        if weekday not in MARKET_DAYS:
            log.info(f"Weekend — sleeping 1 hour...")
            time.sleep(3600)
            continue

        # Check each scheduled time
        current_time = now.strftime("%H:%M")

        for sched_time, (mode, label) in SCHEDULE.items():
            task_key = f"{today}_{sched_time}"

            # Already done today?
            if task_key in done_tasks:
                continue

            # Is it time? (within 2 minute window)
            sched_h, sched_m = map(int, sched_time.split(":"))
            sched_mins = sched_h * 60 + sched_m
            curr_h, curr_m = map(int, current_time.split(":"))
            curr_mins = curr_h * 60 + curr_m

            if 0 <= curr_mins - sched_mins <= 2:
                log.info(f"TIME: {sched_time} — Running {label}")
                success = run_task(mode, label)
                if success:
                    done_tasks[task_key] = current_time
                    save_done(done_tasks)
                # Small delay after running
                time.sleep(5)

        # Sleep 30 seconds before next check
        time.sleep(30)


if __name__ == "__main__":
    main()
