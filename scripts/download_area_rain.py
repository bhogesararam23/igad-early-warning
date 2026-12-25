"""Bring the second rainfall source up to date: NOAA ARC2, averaged around each site.

It is stored as one small table with a row per day and a column per site. It only
checks flood warnings that come from the main daily source; it never sets a level.
Only maintainers run this script. The application never contacts this service.
Install scripts/requirements.txt first.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from download_monthly_data import fetch

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
AREA_RAIN_PATH = ROOT / "data" / "raw" / "area_rain_daily.csv.gz"
ARC2_URL = "https://ftp.cpc.ncep.noaa.gov/fews/fewsdata/africa/arc2/geotiff/africa_arc.{day:%Y%m%d}.tif.zip"
FIRST_DAY = date(1994, 1, 1)
RADIUS_KM = 100
# Recent days are replaced, because NOAA can still correct them.
REVISION_DAYS = 14
# Gentle on the provider. A day is about 200 kB, the whole archive about 2 GB.
CONNECTIONS = 4
SAVE_EVERY_DAYS = 200


def log(message: str) -> None:
    print(message, flush=True)


def read_table() -> dict[str, dict[str, str]]:
    if not AREA_RAIN_PATH.exists():
        return {}
    with gzip.open(AREA_RAIN_PATH, "rt", encoding="utf-8", newline="") as handle:
        return {row.pop("date"): row for row in csv.DictReader(handle)}


def write_table(table: dict[str, dict[str, str]], site_ids: list[str]) -> None:
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["date", *site_ids])
    for day in sorted(table):
        writer.writerow([day, *(table[day].get(site, "") for site in site_ids)])
    # Written beside the old file and swapped in, so an interruption cannot damage it.
    partial = AREA_RAIN_PATH.with_name(AREA_RAIN_PATH.name + ".part")
    partial.write_bytes(gzip.compress(text.getvalue().encode("utf-8"), mtime=0))
    partial.replace(AREA_RAIN_PATH)


def days_to_fetch(table: dict, site_ids: list[str], end: date) -> list[date]:
    """New days, recent days, and days that lack a site. Days NOAA never published stay empty."""
    days = [FIRST_DAY + timedelta(days=offset) for offset in range((end - FIRST_DAY).days + 1)]
    recent = end - timedelta(days=REVISION_DAYS)
    known = {day for day, row in table.items() if set(site_ids) <= set(row)}
    return [day for day in days if day > recent or day.isoformat() not in known]


def area_mean(grid: np.ndarray, transform, location: dict) -> str:
    """Mean of the cells whose centre is within the radius, or empty without data."""
    rows, columns = np.indices(grid.shape)
    east = (transform.c + (columns + 0.5) * transform.a - location["longitude"]) * 111.3
    north = (transform.f + (rows + 0.5) * transform.e - location["latitude"]) * 110.6
    near = np.hypot(east * np.cos(np.radians(location["latitude"])), north) <= RADIUS_KM
    values = grid[near & (grid >= 0)]
    return f"{values.mean():.2f}" if values.size else ""


def sample_day(day: date, locations: list[dict]) -> dict[str, str]:
    content = fetch(ARC2_URL.format(day=day))
    if content is None:
        return {location["id"]: "" for location in locations}
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
        image = archive.read(next(name for name in archive.namelist() if name.endswith(".tif")))
    except zipfile.BadZipFile:
        log(f"ARC2 {day} is damaged at the source")
        return {location["id"]: "" for location in locations}
    from rasterio.io import MemoryFile
    from rasterio.windows import from_bounds

    result = {}
    with MemoryFile(image) as memory, memory.open() as raster:
        for location in locations:
            x, y = location["longitude"], location["latitude"]
            window = from_bounds(x - 1.2, y - 1.2, x + 1.2, y + 1.2, raster.transform).round_offsets().round_lengths()
            grid = raster.read(1, window=window)
            result[location["id"]] = area_mean(grid, raster.window_transform(window), location)
    return result


def main() -> None:
    locations = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["locations"]
    site_ids = [location["id"] for location in locations]
    table = read_table()
    days = days_to_fetch(table, site_ids, date.today() - timedelta(days=1))
    for start in range(0, len(days), SAVE_EVERY_DAYS):
        chunk = days[start : start + SAVE_EVERY_DAYS]
        with ThreadPoolExecutor(CONNECTIONS) as pool:
            for day, row in zip(chunk, pool.map(lambda item: sample_day(item, locations), chunk)):
                # A file that is late or withdrawn must not erase a known day.
                if any(row.values()) or day.isoformat() not in table:
                    table[day.isoformat()] = row
        while table and not any(table[max(table)].values()):
            del table[max(table)]  # not published yet, so ask again next time
        write_table(table, site_ids)
        log(f"ARC2 rain to {chunk[-1]}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"Download failed: {exc}")
        sys.exit(1)
