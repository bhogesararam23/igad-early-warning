"""Download open climate and river-discharge archives for offline use.

This script is the only part of the project that contacts external services.
The running application never calls these APIs.
"""

from __future__ import annotations

import csv
import gzip
import json
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
CLIMATE_DIR = ROOT / "data" / "raw" / "climate"
DISCHARGE_DIR = ROOT / "data" / "raw" / "discharge"
START_YEAR = 1994
DISCHARGE_START_YEAR = 1997
END_DATE = "2026-12-15"
CHUNK_YEARS = 5
CLIMATE_VARS = [
    "precipitation_sum",
    "rain_sum",
    "precipitation_hours",
    "temperature_2m_max",
    "temperature_2m_min",
    "et0_fao_evapotranspiration",
]
USER_AGENT = "igad-early-warning/1.0 (open-data archive; offline early warning)"
PAUSE_SECONDS = 1.4


def log(message: str) -> None:
    print(message, flush=True)


def fetch_json(url: str, retries: int = 8) -> dict:
    last_error: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8"))
            time.sleep(PAUSE_SECONDS)
            return payload
        except urllib.error.HTTPError as exc:
            last_error = exc
            wait = 8 * (attempt + 1) if exc.code == 429 else 2 * (attempt + 1)
            log(f"HTTP {exc.code} for archive request; waiting {wait}s")
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            wait = 3 * (attempt + 1)
            log(f"Retry after error: {exc}; waiting {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Failed to fetch {url}: {last_error}")


def write_csv_gz(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def year_windows(start_year: int, end_date: str) -> list[tuple[str, str]]:
    end_year = int(end_date[:4])
    windows = []
    year = start_year
    while year <= end_year:
        chunk_end_year = min(year + CHUNK_YEARS - 1, end_year)
        start = f"{year}-01-01"
        end = end_date if chunk_end_year == end_year else f"{chunk_end_year}-12-31"
        windows.append((start, end))
        year = chunk_end_year + 1
    return windows


def climate_url(latitude: float, longitude: float, start_date: str, end_date: str) -> str:
    query = urllib.parse.urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "daily": ",".join(CLIMATE_VARS),
            "timezone": "GMT",
        }
    )
    return f"https://archive-api.open-meteo.com/v1/archive?{query}"


def discharge_url(latitude: float, longitude: float, start_date: str, end_date: str) -> str:
    query = urllib.parse.urlencode(
        {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "daily": "river_discharge",
            "timezone": "GMT",
        }
    )
    return f"https://flood-api.open-meteo.com/v1/flood?{query}"


def download_climate(location: dict) -> dict:
    path = CLIMATE_DIR / f"{location['id']}.csv.gz"
    if path.exists() and path.stat().st_size > 1000:
        log(f"Climate {location['id']} already present")
        return {"cached": True, "path": str(path)}
    rows = []
    grid = {}
    for start, end in year_windows(START_YEAR, END_DATE):
        log(f"Climate {location['id']} {start}..{end}")
        payload = fetch_json(climate_url(location["latitude"], location["longitude"], start, end))
        daily = payload["daily"]
        grid = {
            "grid_latitude": payload.get("latitude"),
            "grid_longitude": payload.get("longitude"),
            "elevation_m": payload.get("elevation"),
        }
        for index, day in enumerate(daily["time"]):
            row = {"date": day}
            for variable in CLIMATE_VARS:
                row[variable] = daily.get(variable, [None] * len(daily["time"]))[index]
            rows.append(row)
    write_csv_gz(path, ["date", *CLIMATE_VARS], rows)
    return {
        **grid,
        "records": len(rows),
        "start": rows[0]["date"] if rows else None,
        "end": rows[-1]["date"] if rows else None,
    }


def discharge_stats(latitude: float, longitude: float) -> tuple[float, float, int] | None:
    payload = fetch_json(discharge_url(latitude, longitude, "2018-01-01", "2020-12-31"))
    values = [value for value in payload.get("daily", {}).get("river_discharge", []) if value is not None]
    if not values:
        return None
    return statistics.median(values), max(values), len(values)


def snap_river_cell(location: dict) -> tuple[float, float] | None:
    seed_lat = location.get("river_latitude", location["latitude"])
    seed_lon = location.get("river_longitude", location["longitude"])
    best: tuple[float, float, float] | None = None
    for dlat in (0.0, 0.1, -0.1):
        for dlon in (0.0, 0.1, -0.1):
            stats = discharge_stats(seed_lat + dlat, seed_lon + dlon)
            if stats is None:
                continue
            median, maximum, _count = stats
            if median < 1.0 and maximum < 5.0:
                continue
            candidate = (median, seed_lat + dlat, seed_lon + dlon)
            if best is None or candidate[0] > best[0]:
                best = candidate
    if best is None:
        return None
    return best[1], best[2]


def download_discharge(location: dict, latitude: float, longitude: float) -> dict:
    path = DISCHARGE_DIR / f"{location['id']}.csv.gz"
    if path.exists() and path.stat().st_size > 200:
        log(f"Discharge {location['id']} already present")
        return {"cached": True, "path": str(path)}
    rows = []
    grid = {}
    valid = 0
    for start, end in year_windows(DISCHARGE_START_YEAR, END_DATE):
        log(f"Discharge {location['id']} {start}..{end}")
        payload = fetch_json(discharge_url(latitude, longitude, start, end))
        daily = payload["daily"]
        grid = {
            "grid_latitude": payload.get("latitude"),
            "grid_longitude": payload.get("longitude"),
        }
        for day, value in zip(daily["time"], daily["river_discharge"]):
            if value is not None:
                valid += 1
            rows.append({"date": day, "river_discharge": value})
    write_csv_gz(path, ["date", "river_discharge"], rows)
    return {
        **grid,
        "records": len(rows),
        "valid_records": valid,
        "start": rows[0]["date"] if rows else None,
        "end": rows[-1]["date"] if rows else None,
        "requested_latitude": latitude,
        "requested_longitude": longitude,
    }


def main() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    manifest = {
        "generated_on": date.today().isoformat(),
        "climate_source": "open-meteo-era5",
        "discharge_source": "open-meteo-glofas",
        "locations": {},
    }
    for location in catalog["locations"]:
        climate_meta = download_climate(location)
        river_meta = None
        if location.get("river_name"):
            seed_lat = location.get("river_latitude", location["latitude"])
            seed_lon = location.get("river_longitude", location["longitude"])
            stats = discharge_stats(seed_lat, seed_lon)
            snapped = (seed_lat, seed_lon) if stats and (stats[0] >= 1.0 or stats[1] >= 5.0) else snap_river_cell(location)
            if snapped:
                river_meta = download_discharge(location, snapped[0], snapped[1])
            else:
                log(f"No usable river cell for {location['id']}")
        manifest["locations"][location["id"]] = {"climate": climate_meta, "discharge": river_meta}
        log(f"Done {location['id']}")
    manifest_path = ROOT / "data" / "raw" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log(f"Wrote {manifest_path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"Download failed: {exc}")
        sys.exit(1)
