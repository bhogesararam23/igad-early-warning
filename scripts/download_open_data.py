"""Download open climate and river-discharge archives for offline use.

This script is the only part of the project that contacts external services.
The running application never calls these APIs.
"""

from __future__ import annotations

import csv
import gzip
import json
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
PAUSE_SECONDS = 4.0


def log(message: str) -> None:
    print(message, flush=True)


def fetch_json(url: str, retries: int = 10):
    last_error: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = json.loads(response.read().decode("utf-8"))
            time.sleep(PAUSE_SECONDS)
            return payload
        except urllib.error.HTTPError as exc:
            last_error = exc
            wait = 20 * (attempt + 1) if exc.code == 429 else 3 * (attempt + 1)
            log(f"HTTP {exc.code}; waiting {wait}s")
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            wait = 5 * (attempt + 1)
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


def as_list(payload):
    return payload if isinstance(payload, list) else [payload]


def download_climate_batch(locations: list[dict]) -> dict:
    missing = [location for location in locations if not (CLIMATE_DIR / f"{location['id']}.csv.gz").exists()]
    results = {location["id"]: {"cached": True} for location in locations if location not in missing}
    if not missing:
        log("All climate files already present")
        return results

    series = {location["id"]: [] for location in missing}
    meta = {location["id"]: {} for location in missing}
    latitudes = ",".join(str(location["latitude"]) for location in missing)
    longitudes = ",".join(str(location["longitude"]) for location in missing)

    for start, end in year_windows(START_YEAR, END_DATE):
        log(f"Climate batch {start}..{end} for {len(missing)} locations")
        query = urllib.parse.urlencode(
            {
                "latitude": latitudes,
                "longitude": longitudes,
                "start_date": start,
                "end_date": end,
                "daily": ",".join(CLIMATE_VARS),
                "timezone": "GMT",
            }
        )
        payload = as_list(fetch_json(f"https://archive-api.open-meteo.com/v1/archive?{query}"))
        if len(payload) != len(missing):
            raise RuntimeError(f"Expected {len(missing)} climate payloads, got {len(payload)}")
        for location, item in zip(missing, payload):
            daily = item["daily"]
            meta[location["id"]] = {
                "grid_latitude": item.get("latitude"),
                "grid_longitude": item.get("longitude"),
                "elevation_m": item.get("elevation"),
            }
            for index, day in enumerate(daily["time"]):
                row = {"date": day}
                for variable in CLIMATE_VARS:
                    row[variable] = daily.get(variable, [None] * len(daily["time"]))[index]
                series[location["id"]].append(row)

    for location in missing:
        rows = series[location["id"]]
        write_csv_gz(CLIMATE_DIR / f"{location['id']}.csv.gz", ["date", *CLIMATE_VARS], rows)
        results[location["id"]] = {
            **meta[location["id"]],
            "records": len(rows),
            "start": rows[0]["date"] if rows else None,
            "end": rows[-1]["date"] if rows else None,
        }
        log(f"Wrote climate {location['id']} ({len(rows)} days)")
    return results


def download_discharge_batch(locations: list[dict]) -> dict:
    river_locations = [location for location in locations if location.get("river_name")]
    missing = [
        location
        for location in river_locations
        if not (DISCHARGE_DIR / f"{location['id']}.csv.gz").exists()
    ]
    results = {
        location["id"]: {"cached": True}
        for location in river_locations
        if (DISCHARGE_DIR / f"{location['id']}.csv.gz").exists()
    }
    if not missing:
        log("All discharge files already present")
        return results

    series = {location["id"]: [] for location in missing}
    meta = {location["id"]: {} for location in missing}
    latitudes = ",".join(str(location.get("river_latitude", location["latitude"])) for location in missing)
    longitudes = ",".join(str(location.get("river_longitude", location["longitude"])) for location in missing)

    for start, end in year_windows(DISCHARGE_START_YEAR, END_DATE):
        log(f"Discharge batch {start}..{end} for {len(missing)} rivers")
        query = urllib.parse.urlencode(
            {
                "latitude": latitudes,
                "longitude": longitudes,
                "start_date": start,
                "end_date": end,
                "daily": "river_discharge",
                "timezone": "GMT",
            }
        )
        payload = as_list(fetch_json(f"https://flood-api.open-meteo.com/v1/flood?{query}"))
        if len(payload) != len(missing):
            raise RuntimeError(f"Expected {len(missing)} discharge payloads, got {len(payload)}")
        for location, item in zip(missing, payload):
            daily = item["daily"]
            meta[location["id"]] = {
                "grid_latitude": item.get("latitude"),
                "grid_longitude": item.get("longitude"),
                "river_name": location.get("river_name"),
            }
            for day, value in zip(daily["time"], daily["river_discharge"]):
                series[location["id"]].append({"date": day, "river_discharge": value})

    for location in missing:
        rows = series[location["id"]]
        valid = sum(1 for row in rows if row["river_discharge"] not in (None, ""))
        if valid < 365:
            log(f"Skipping weak discharge series for {location['id']} ({valid} valid days)")
            results[location["id"]] = {"skipped": True, "valid_records": valid}
            continue
        write_csv_gz(DISCHARGE_DIR / f"{location['id']}.csv.gz", ["date", "river_discharge"], rows)
        results[location["id"]] = {
            **meta[location["id"]],
            "records": len(rows),
            "valid_records": valid,
            "start": rows[0]["date"] if rows else None,
            "end": rows[-1]["date"] if rows else None,
        }
        log(f"Wrote discharge {location['id']} ({valid} valid days)")
    return results


def main() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    locations = catalog["locations"]
    climate_meta = download_climate_batch(locations)
    discharge_meta = download_discharge_batch(locations)
    manifest = {
        "generated_on": date.today().isoformat(),
        "climate_source": "open-meteo-era5",
        "discharge_source": "open-meteo-glofas",
        "locations": {
            location["id"]: {
                "climate": climate_meta.get(location["id"]),
                "discharge": discharge_meta.get(location["id"]),
            }
            for location in locations
        },
    }
    manifest_path = ROOT / "data" / "raw" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log(f"Wrote {manifest_path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"Download failed: {exc}")
        sys.exit(1)
