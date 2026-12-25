"""Bring the daily climate and river archives up to date.

Existing files are extended, and their most recent months are fetched again
because providers revise recent values. Missing files are downloaded in full.
Only maintainers run this script. The application never contacts these services.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
CLIMATE_DIR = ROOT / "data" / "raw" / "climate"
DISCHARGE_DIR = ROOT / "data" / "raw" / "discharge"
MANIFEST_PATH = ROOT / "data" / "raw" / "manifest.json"
CLIMATE_START = date(1994, 1, 1)
DISCHARGE_START = date(1997, 1, 1)
# Both climate providers have complete data by then.
REPORTING_DELAY_DAYS = 5
# Recent values are provisional, so this much of each file is replaced.
REVISION_DAYS = 120
CHUNK_YEARS = 5
CLIMATE_VARS = [
    "precipitation_sum",
    "rain_sum",
    "precipitation_hours",
    "temperature_2m_max",
    "temperature_2m_min",
    "et0_fao_evapotranspiration",
]
ERA5 = "open-meteo-era5"
POWER = "nasa-power"
USER_AGENT = "igad-early-warning/1.0 (open-data archive; offline early warning)"
PAUSE_SECONDS = 1.2
POWER_FILL = -999.0


def log(message: str) -> None:
    print(message, flush=True)


def fetch_json(base: str, params: dict, retries: int = 5):
    url = f"{base}?{urllib.parse.urlencode(params)}"
    last_error: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = json.loads(response.read().decode("utf-8"))
            time.sleep(PAUSE_SECONDS)
            return payload
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and b"Daily" in exc.read():
                raise RuntimeError(f"Daily request limit reached at {base}") from exc
            last_error = exc
            wait = 15 * (attempt + 1) if exc.code == 429 else 3 * (attempt + 1)
        except (OSError, json.JSONDecodeError) as exc:
            last_error = exc
            wait = 4 * (attempt + 1)
        log(f"Retry after error: {last_error}; waiting {wait}s")
        time.sleep(wait)
    raise RuntimeError(f"Failed to fetch {base}: {last_error}")


def read_csv_gz(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv_gz(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # A fixed timestamp keeps unchanged data byte-identical in git.
    # Written beside the old file and swapped in, so an interruption cannot damage it.
    partial = path.with_name(path.name + ".part")
    with partial.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as packed:
        lines = [",".join(fieldnames)]
        lines += [",".join("" if row.get(name) is None else str(row[name]) for name in fieldnames) for row in rows]
        packed.write(("\r\n".join(lines) + "\r\n").encode("utf-8"))
    partial.replace(path)


def fetch_start(rows: list[dict], first_day: date) -> date:
    """First day to request: everything, or only the part that may still change."""
    if not rows:
        return first_day
    return max(first_day, date.fromisoformat(rows[-1]["date"]) - timedelta(days=REVISION_DAYS))


def merge_rows(existing: list[dict], fetched: list[dict], value: str) -> list[dict]:
    """Replace existing days with fetched ones, but never a value with a blank."""
    merged = {row["date"]: row for row in existing}
    for row in fetched:
        if row.get(value) is None and merged.get(row["date"], {}).get(value) not in (None, ""):
            continue
        merged[row["date"]] = row
    rows = [merged[day] for day in sorted(merged)]
    while rows and rows[-1].get(value) in (None, ""):
        rows.pop()
    return rows


def clean_power(value):
    if value is None:
        return None
    number = float(value)
    return None if number <= POWER_FILL + 1 else number


def fetch_power(location: dict, start: date, end: date) -> list[dict]:
    payload = fetch_json(
        "https://power.larc.nasa.gov/api/temporal/daily/point",
        {
            "parameters": "PRECTOTCORR,T2M_MAX,T2M_MIN",
            "community": "AG",
            "longitude": location["longitude"],
            "latitude": location["latitude"],
            "start": start.strftime("%Y%m%d"),
            "end": end.strftime("%Y%m%d"),
            "format": "JSON",
        },
    )
    params = payload["properties"]["parameter"]
    rows = []
    for stamp, precip in params["PRECTOTCORR"].items():
        rain = clean_power(precip)
        rows.append(
            {
                "date": datetime.strptime(stamp, "%Y%m%d").date().isoformat(),
                "precipitation_sum": rain,
                "rain_sum": rain,
                "temperature_2m_max": clean_power(params["T2M_MAX"].get(stamp)),
                "temperature_2m_min": clean_power(params["T2M_MIN"].get(stamp)),
            }
        )
    return rows


def fetch_era5(location: dict, start: date, end: date) -> list[dict]:
    rows = []
    for first, last in windows(start, end):
        payload = fetch_json(
            "https://archive-api.open-meteo.com/v1/archive",
            {
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "start_date": first.isoformat(),
                "end_date": last.isoformat(),
                "daily": ",".join(CLIMATE_VARS),
                "timezone": "GMT",
            },
        )
        daily = payload["daily"]
        for index, day in enumerate(daily["time"]):
            rows.append({"date": day, **{name: daily[name][index] for name in CLIMATE_VARS}})
    return rows


def windows(start: date, end: date) -> list[tuple[date, date]]:
    result = []
    while start <= end:
        last = min(date(start.year + CHUNK_YEARS - 1, 12, 31), end)
        result.append((start, last))
        start = last + timedelta(days=1)
    return result


def update_climate(location: dict, source: str, end: date) -> dict:
    path = CLIMATE_DIR / f"{location['id']}.csv.gz"
    existing = read_csv_gz(path)
    start = fetch_start(existing, CLIMATE_START)
    log(f"Climate {location['id']} from {source}, {start} to {end}")
    fetch = fetch_era5 if source == ERA5 else fetch_power
    rows = merge_rows(existing, fetch(location, start, end), "precipitation_sum")
    write_csv_gz(path, ["date", *CLIMATE_VARS], rows)
    return {"source": source, "records": len(rows), "start": rows[0]["date"], "end": rows[-1]["date"]}


def update_discharge(locations: list[dict], end: date, record) -> None:
    """Update all rivers that need the same period in one request per window.

    Calls record(site, metadata) for each file written, so a later failure
    cannot leave the manifest describing an older file.
    """
    groups: dict[date, list[dict]] = {}
    existing = {}
    for location in locations:
        existing[location["id"]] = read_csv_gz(DISCHARGE_DIR / f"{location['id']}.csv.gz")
        groups.setdefault(fetch_start(existing[location["id"]], DISCHARGE_START), []).append(location)

    for start, members in groups.items():
        fetched = {location["id"]: [] for location in members}
        meta = {}
        for first, last in windows(start, end):
            log(f"Discharge {first} to {last} for {len(members)} rivers")
            payload = fetch_json(
                "https://flood-api.open-meteo.com/v1/flood",
                {
                    "latitude": ",".join(str(item["river_latitude"]) for item in members),
                    "longitude": ",".join(str(item["river_longitude"]) for item in members),
                    "start_date": first.isoformat(),
                    "end_date": last.isoformat(),
                    "daily": "river_discharge",
                    "timezone": "GMT",
                },
            )
            payload = payload if isinstance(payload, list) else [payload]
            if len(payload) != len(members):
                raise RuntimeError(f"Expected {len(members)} discharge series, got {len(payload)}")
            for location, item in zip(members, payload):
                meta[location["id"]] = {"grid_latitude": item["latitude"], "grid_longitude": item["longitude"]}
                fetched[location["id"]] += [
                    {"date": day, "river_discharge": value}
                    for day, value in zip(item["daily"]["time"], item["daily"]["river_discharge"])
                ]
        for location in members:
            key = location["id"]
            rows = merge_rows(existing[key], fetched[key], "river_discharge")
            write_csv_gz(DISCHARGE_DIR / f"{key}.csv.gz", ["date", "river_discharge"], rows)
            record(key, {
                **meta[key],
                "river_name": location["river_name"],
                "records": len(rows),
                "start": rows[0]["date"],
                "end": rows[-1]["date"],
            })


def write_manifest(entries: dict) -> None:
    manifest = {
        "generated_on": date.today().isoformat(),
        "climate_source": f"{ERA5} or {POWER}, see each site",
        "discharge_source": "open-meteo-glofas",
        "locations": entries,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def update(end: date) -> list[str]:
    """Update every archive and return the ones that failed, which keep their old files."""
    failed = []
    locations = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["locations"]
    previous = {}
    if MANIFEST_PATH.exists():
        previous = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["locations"]
    entries = {item["id"]: previous.get(item["id"], {"climate": None, "discharge": None}) for item in locations}
    for location in locations:
        # A site keeps its source, because mixing sources inside one record would look like a change in climate.
        climate = entries[location["id"]].get("climate") or {}
        source = climate.get("source", POWER)
        # Already updated for this end date, so a repeat run only asks for what is missing.
        if climate.get("end", "") >= end.isoformat() and (CLIMATE_DIR / f"{location['id']}.csv.gz").exists():
            continue
        try:
            entries[location["id"]]["climate"] = update_climate(location, source, end)
        except (RuntimeError, KeyError) as exc:
            log(f"Skipped {location['id']}: {exc}")
            failed.append(location["id"])
        write_manifest(entries)

    def record_river(key: str, meta: dict) -> None:
        entries[key]["discharge"] = meta
        write_manifest(entries)

    try:
        update_discharge([item for item in locations if item.get("river_name")], end, record_river)
    except (RuntimeError, KeyError) as exc:
        log(f"Skipped rivers: {exc}")
        failed.append("rivers")
    return failed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", type=date.fromisoformat, help="last day to fetch, YYYY-MM-DD")
    args = parser.parse_args()
    end = args.end or date.today() - timedelta(days=REPORTING_DELAY_DAYS)
    failed = update(end)
    if failed:
        log(f"Not updated: {', '.join(failed)}. Run the script again before publishing.")
        sys.exit(1)
    log(f"Archive updated to {end}")


if __name__ == "__main__":
    main()
