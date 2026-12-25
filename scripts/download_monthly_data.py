"""Bring the monthly satellite archives up to date: CHIRPS rainfall and vegetation.

Both are stored as one small table with a row per month and a column per site.
Only maintainers run this script. The application never contacts these services.
Install scripts/requirements.txt first.
"""

from __future__ import annotations

import argparse
import csv
import http.client
import json
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
RAINFALL_PATH = ROOT / "data" / "raw" / "chirps_monthly.csv"
VEGETATION_PATH = ROOT / "data" / "raw" / "vegetation_monthly.csv"
# One year before the climatology, so 12-month totals exist from January 1994.
RAINFALL_START = (1993, 1)
# Preliminary CHIRPS months are replaced by final ones a few weeks later.
REVISION_MONTHS = 3
CHIRPS_URL = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/africa/tifs/chirps-v3.0.{year}.{month:02d}.tif"
HDX_URL = "https://data.humdata.org/api/3/action/package_show?id={iso}-ndvi-subnational"
# Average of 5 x 5 cells, about 28 km wide, so one odd cell cannot decide a level.
CELL_RADIUS = 2
USER_AGENT = "open-data-archive/1.0"
PAUSE_SECONDS = 0.5


def log(message: str) -> None:
    print(message, flush=True)


def fetch(url: str, headers: dict[str, str] | None = None, retries: int = 6) -> bytes | None:
    """File content, or None when the provider does not have the file."""
    last_error: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                content = response.read()
            time.sleep(PAUSE_SECONDS)
            return content
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            last_error = exc
        except (OSError, http.client.HTTPException) as exc:
            last_error = exc
        time.sleep(4 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def month_range(start: tuple[int, int], end: tuple[int, int]) -> list[tuple[int, int]]:
    first, last = start[0] * 12 + start[1] - 1, end[0] * 12 + end[1] - 1
    return [(index // 12, index % 12 + 1) for index in range(first, last + 1)]


def read_table(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {row.pop("month"): row for row in csv.DictReader(handle)}


def write_table(path: Path, table: dict[str, dict], site_ids: list[str]) -> None:
    # Written beside the old file and swapped in, so an interruption cannot damage it.
    partial = path.with_name(path.name + ".part")
    with partial.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["month", *site_ids])
        for month in sorted(table):
            writer.writerow([month, *(table[month].get(site, "") for site in site_ids)])
    partial.replace(path)


def months_to_fetch(table: dict, site_ids: list[str], end: tuple[int, int]) -> list[tuple[int, int]]:
    """Months that are absent, incomplete, or recent enough to be revised."""
    months = month_range(RAINFALL_START, end)
    recent = set(months[-REVISION_MONTHS:])
    return [
        month
        for month in months
        if month in recent or any(table.get("%d-%02d" % month, {}).get(site, "") == "" for site in site_ids)
    ]


def sample_rainfall(content: bytes, locations: list[dict]) -> dict[str, str]:
    from rasterio.io import MemoryFile

    with MemoryFile(content) as memory, memory.open() as raster:
        grid = raster.read(1)
        result = {}
        for location in locations:
            row, column = raster.index(location["longitude"], location["latitude"])
            cells = grid[
                row - CELL_RADIUS : row + CELL_RADIUS + 1, column - CELL_RADIUS : column + CELL_RADIUS + 1
            ]
            valid = cells[cells >= 0]  # the sea is negative
            result[location["id"]] = f"{valid.mean():.2f}" if valid.size else ""
    return result


def update_rainfall(locations: list[dict], end: tuple[int, int]) -> None:
    table = read_table(RAINFALL_PATH)
    site_ids = [location["id"] for location in locations]
    for year, month in months_to_fetch(table, site_ids, end):
        content = fetch(CHIRPS_URL.format(year=year, month=month))
        if content is None:
            log(f"CHIRPS {year}-{month:02d} is not published")
            continue
        table[f"{year}-{month:02d}"] = sample_rainfall(content, locations)
        write_table(RAINFALL_PATH, table, site_ids)
        log(f"CHIRPS {year}-{month:02d}")


def monthly_vegetation(lines, areas: dict[tuple[str, str], list[str]]) -> dict[str, dict[str, str]]:
    """Pixel-weighted monthly NDVI per site. A month needs all three ten-day values."""
    totals: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    for row in csv.DictReader(lines):
        for site in areas.get((row["adm_level"], row["PCODE"]), ()):
            if row["vim"]:
                total = totals[(row["date"][:7], site)][row["date"]]
                total[0] += float(row["vim"]) * float(row["n_pixels"])
                total[1] += float(row["n_pixels"])
    table: dict[str, dict[str, str]] = defaultdict(dict)
    for (month, site), dekads in totals.items():
        values = [value / weight for value, weight in dekads.values() if weight]
        if len(values) == 3:
            table[month][site] = f"{sum(values) / 3:.4f}"
    return dict(table)


def update_vegetation(locations: list[dict]) -> None:
    by_country: dict[str, dict] = defaultdict(lambda: defaultdict(list))
    for location in locations:
        area = location.get("vegetation_area")
        if area:
            by_country[area["iso3"]][(str(area["level"]), area["pcode"])].append(location["id"])
    table: dict[str, dict[str, str]] = defaultdict(dict)
    for iso, areas in sorted(by_country.items()):
        package = json.loads(fetch(HDX_URL.format(iso=iso.lower())))["result"]
        resource = next(item for item in package["resources"] if "full" in item["url"])
        for month, values in monthly_vegetation(fetch(resource["url"]).decode("utf-8").splitlines(), areas).items():
            table[month].update(values)
        log(f"Vegetation {iso}")
    write_table(VEGETATION_PATH, table, [location["id"] for location in locations if location.get("vegetation_area")])


def last_finished_month(today: date) -> tuple[int, int]:
    return (today.year - 1, 12) if today.month == 1 else (today.year, today.month - 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["rainfall", "vegetation"], help="update one archive")
    args = parser.parse_args()
    locations = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["locations"]
    if args.only != "vegetation":
        update_rainfall(locations, last_finished_month(date.today()))
    if args.only != "rainfall":
        update_vegetation(locations)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"Download failed: {exc}")
        sys.exit(1)
