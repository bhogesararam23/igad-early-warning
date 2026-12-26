"""Bring every archive up to date and rebuild the results.

Runs the download scripts in order. A source that fails keeps its old data and
does not stop the others, because the flood outlook is only useful for a few days.
Exit code 0: everything is up to date. 1: rebuilt, but some sources failed.
2: the results could not be rebuilt and must not be published.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
DAILY = ("download_open_data.py", "download_area_rain.py", "download_rain_forecast.py")
# Large files that change once a month, so once a week is enough.
MONTHLY = ("download_monthly_data.py",)
MONTHLY_WEEKDAY = 0
TRIES = 2
PAUSE_SECONDS = 60
# A normal run takes a minute or two. A script that hangs must not use up the time of the others.
TIMEOUT_SECONDS = 600


def log(message: str) -> None:
    print(message, flush=True)


def run(script: str) -> bool | None:
    """Whether the script succeeded, or None when it was stopped for taking too long."""
    log(f"--- {script}")
    try:
        return subprocess.run([sys.executable, str(SCRIPTS / script)], check=False, timeout=TIMEOUT_SECONDS).returncode == 0
    except subprocess.TimeoutExpired:
        log(f"{script} was stopped after {TIMEOUT_SECONDS} seconds")
        return None


def download(script: str) -> bool:
    for attempt in range(TRIES):
        if attempt:
            time.sleep(PAUSE_SECONDS)
        result = run(script)
        if result is not False:
            return bool(result)
    return False


def refresh(today: date, everything: bool = False) -> tuple[int, list[str]]:
    scripts = [*DAILY, *(MONTHLY if everything or today.weekday() == MONTHLY_WEEKDAY else ())]
    failed = [script for script in scripts if not download(script)]
    if not run("analyze_climate.py"):
        return 2, failed
    return (1 if failed else 0), failed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="also update the monthly sources, whatever the weekday")
    args = parser.parse_args()
    code, failed = refresh(date.today(), args.all)
    if failed:
        log(f"Not fully updated: {', '.join(failed)}")
    log("The results could not be rebuilt." if code == 2 else "Results rebuilt.")
    sys.exit(code)


if __name__ == "__main__":
    main()
