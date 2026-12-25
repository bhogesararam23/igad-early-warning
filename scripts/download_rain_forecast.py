"""Bring the rain forecasts up to date: NOAA GEFSv12, next five days around each site.

It is stored as one small table with a row per forecast run and a column per site.
Runs from fixed dates in every month show what is normal for a site and how well
past forecasts did. The newest run gives the outlook. It never sets a level.
Only maintainers run this script, after download_area_rain.py. The application
never contacts this service. Install scripts/requirements.txt first.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from download_monthly_data import fetch

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
AREA_RAIN_PATH = ROOT / "data" / "raw" / "area_rain_daily.csv.gz"
FORECAST_PATH = ROOT / "data" / "raw" / "rain_forecast.csv.gz"
# Forecasts made again with the same model for past years, then the daily ones.
PAST_URL = "https://noaa-gefs-retrospective.s3.amazonaws.com/GEFSv12/reforecast/{day:%Y}/{day:%Y%m%d}00/{member}/Days:1-10/apcp_sfc_{day:%Y%m%d}00_{member}.grib2"
DAILY_URL = "https://noaa-gefs-pds.s3.amazonaws.com/gefs.{day:%Y%m%d}/00/atmos/pgrb2sp25/ge{member}.t00z.pgrb2s.0p25.f{hour:03d}"
FIRST_RUN = date(2001, 1, 1)
PAST_END = date(2019, 12, 31)
DAILY_START = date(2020, 9, 24)
RUN_DAYS = (1, 6, 11, 16, 21, 26)
MEMBERS = ("c00", "p01", "p02", "p03", "p04")
STEPS = [(hour - 6, hour) for hour in range(6, 121, 6)]
RADIUS_KM = 50
# Newest runs to try before giving up, because a run can be late.
NEWEST_TRIES = 4
CONNECTIONS = 10
SAVE_EVERY_RUNS = 20


def log(message: str) -> None:
    print(message, flush=True)


def read_table(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        return {row.pop("date"): row for row in csv.DictReader(handle)}


def write_table(table: dict[str, dict[str, str]], site_ids: list[str]) -> None:
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["date", *site_ids])
    for day in sorted(table):
        writer.writerow([day, *(table[day].get(site, "") for site in site_ids)])
    # Written beside the old file and swapped in, so an interruption cannot damage it.
    partial = FORECAST_PATH.with_name(FORECAST_PATH.name + ".part")
    partial.write_bytes(gzip.compress(text.getvalue().encode("utf-8"), mtime=0))
    partial.replace(FORECAST_PATH)


def is_fixed_run(day: date) -> bool:
    return day.day in RUN_DAYS


def runs_to_fetch(table: dict, site_ids: list[str], end: date) -> list[date]:
    """Runs on the fixed dates that are missing or lack a site."""
    days = [FIRST_RUN + timedelta(days=offset) for offset in range((end - FIRST_RUN).days + 1)]
    known = {day for day, row in table.items() if set(site_ids) <= set(row)}
    return [
        day
        for day in days
        if is_fixed_run(day) and (day <= PAST_END or day >= DAILY_START) and day.isoformat() not in known
    ]


def rain_messages(index: str) -> dict[tuple[int, int], tuple[int, int | None]]:
    """Where each needed six-hour rain field starts and ends inside a forecast file."""
    lines = [line.split(":") for line in index.splitlines() if line]
    found = {}
    for number, line in enumerate(lines):
        match = re.match(r"(\d+)-(\d+) (hour|day) acc", line[5]) if line[3] == "APCP" else None
        if match:
            scale = 24 if match[3] == "day" else 1
            step = (int(match[1]) * scale, int(match[2]) * scale)
            if step in STEPS:
                found[step] = (int(line[1]), int(lines[number + 1][1]) if number + 1 < len(lines) else None)
    return found


def fetch_fields(url: str) -> list[bytes]:
    """The needed rain fields of one file, read with a single request."""
    index = fetch(url + ".idx")
    places = rain_messages(index.decode()) if index else {}
    if not places:
        return []
    first = min(start for start, _ in places.values())
    ends = [end for _, end in places.values()]
    last = "" if None in ends else max(ends) - 1
    content = fetch(url, {"Range": f"bytes={first}-{last}"})
    if content is None:
        return []
    fields = [content[start - first : None if end is None else end - first] for start, end in places.values()]
    # A server that ignores the range sends other bytes. Leaving them out makes the run incomplete.
    return [field for field in fields if field.startswith(b"GRIB")]


def near_cells(shape: tuple[int, int], transform, location: dict) -> np.ndarray:
    """Cells of a world grid whose centre is within the radius."""
    rows, columns = np.indices(shape)
    east = (transform.c + (columns + 0.5) * transform.a - location["longitude"] + 180) % 360 - 180
    north = transform.f + (rows + 0.5) * transform.e - location["latitude"]
    return np.hypot(east * 111.3 * np.cos(np.radians(location["latitude"])), north * 110.6) <= RADIUS_KM


def site_means(field: bytes, locations: list[dict], masks: dict) -> list[float]:
    from rasterio.io import MemoryFile

    with MemoryFile(field) as memory, memory.open() as raster:
        grid = np.maximum(raster.read(1), 0)
        for location in locations:
            key = (location["id"], grid.shape, raster.transform)
            if key not in masks:
                masks[key] = near_cells(grid.shape, raster.transform, location)
        return [float(grid[masks[location["id"], grid.shape, raster.transform]].mean()) for location in locations]


def sample_run(day: date, locations: list[dict], masks: dict) -> dict[str, str] | None:
    """Five-day rain around each site, averaged over the members, or None when the run is incomplete."""
    if day <= PAST_END:
        urls = [PAST_URL.format(day=day, member=member) for member in MEMBERS]
    else:
        urls = [DAILY_URL.format(day=day, member=member, hour=hour) for member in MEMBERS for _, hour in STEPS]
    with ThreadPoolExecutor(CONNECTIONS) as pool:
        fields = [field for part in pool.map(fetch_fields, urls) for field in part]
    if len(fields) != len(MEMBERS) * len(STEPS):
        return None
    total = np.sum([site_means(field, locations, masks) for field in fields], axis=0) / len(MEMBERS)
    return {location["id"]: f"{value:.2f}" for location, value in zip(locations, total)}


def main() -> None:
    locations = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["locations"]
    site_ids = [location["id"] for location in locations]
    table, masks = read_table(FORECAST_PATH), {}
    # The outlook also needs the measured rain of the day before, so a newer run is of no use.
    end = date.fromisoformat(max(read_table(AREA_RAIN_PATH))) + timedelta(days=1)

    for count, day in enumerate(runs_to_fetch(table, site_ids, end), 1):
        row = sample_run(day, locations, masks)
        if row is None:
            log(f"Forecast {day} is not complete")
            continue
        table[day.isoformat()] = row
        if count % SAVE_EVERY_RUNS == 0:
            write_table(table, site_ids)
            log(f"Forecasts to {day}")

    for back in range(NEWEST_TRIES):
        day = end - timedelta(days=back)
        if day.isoformat() not in table and (row := sample_run(day, locations, masks)):
            table[day.isoformat()] = row
        if day.isoformat() in table:
            break
    # Between the fixed dates only the newest run is kept.
    newest = max(table)
    table = {day: row for day, row in table.items() if day == newest or is_fixed_run(date.fromisoformat(day))}
    write_table(table, site_ids)
    log(f"Newest forecast: {newest}")
    if date.fromisoformat(newest) < date.today() - timedelta(days=NEWEST_TRIES):
        raise RuntimeError("the newest forecast is too old; check that download_area_rain.py is up to date")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"Download failed: {exc}")
        sys.exit(1)
