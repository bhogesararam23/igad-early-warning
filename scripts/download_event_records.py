"""Build the lists of recorded floods and droughts used to check the warnings.

Floods come from the Dartmouth Flood Observatory (to 2019), GLIDE, and Groundsource
(news reports), droughts from GLIDE. An official record is kept only when it names a
monitored place, a news flood only when at least two records lie close to one.
Install scripts/requirements.txt first. The application never runs this script.
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import tempfile
import time
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
OUTPUT_DIR = ROOT / "data" / "validation"
HDX_URL = "https://data.humdata.org/api/3/action/package_show?id="
GROUNDSOURCE_URL = "https://zenodo.org/api/records/24553440/files/groundsource.parquet/content"
USER_AGENT = "igad-early-warning/1.0 (open-data archive; offline early warning)"
FIRST_YEAR = 1994
ISO = {
    "Djibouti": "dji",
    "Eritrea": "eri",
    "Ethiopia": "eth",
    "Kenya": "ken",
    "Somalia": "som",
    "South Sudan": "ssd",
    "Sudan": "sdn",
    "Uganda": "uga",
}
# Spellings used in reports, for sites whose name is not enough.
SPELLINGS = {
    "dj-djibouti": ["djibouti city", "capital"],
    "et-gambela": ["gambel"],
    "et-semera": ["semera", "dubti", "asayita", "asaita"],
    "ke-kisumu": ["kisumu", "nyando", "kano plain"],
    "ke-lodwar": ["lodwar", "turkana"],
    "sd-el-fasher": ["fasher"],
    "so-baidoa": ["baidoa", "baydhaba"],
    "so-beledweyne": ["belet weyne", "belet-weyne", "beletweyne", "beledweyne", "belet wayne"],
    "so-galkayo": ["galkayo", "galkacyo", "gaalkacyo"],
    "so-kismayo": ["kismayo", "kismaayo", "jamame"],
    "ug-mbale": ["mbale", "bududa", "manafwa"],
}
# GLIDE gives a start date only.
ASSUMED_DURATION = timedelta(days=14)
MAX_DURATION = timedelta(days=60)
# Reports of the same site closer than this describe one flood.
SAME_FLOOD_GAP = timedelta(days=21)
# News reports count when they lie this close to the site and cover a small enough area.
NEWS_RADIUS_KM = 25
NEWS_MAX_AREA_KM2 = 10_000
# Reports this close in time describe one flood, and one record alone is not enough.
NEWS_GAP = timedelta(days=7)
NEWS_MIN_REPORTS = 2
# Repeated drought notices within this time describe one emergency.
SAME_DROUGHT_GAP = timedelta(days=270)


def fetch(url: str, retries: int = 5) -> bytes:
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read()
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(4 * (attempt + 1))
    raise AssertionError("unreachable")


def hdx_file(dataset: str, suffix: str) -> bytes:
    resources = json.loads(fetch(HDX_URL + dataset))["result"]["resources"]
    return fetch(next(item["url"] for item in resources if item["url"].lower().endswith(suffix)))


def named_sites(text: str, locations: list[dict]) -> list[str]:
    """Monitored sites mentioned in a description."""
    text = html.unescape(text).lower()
    return [
        location["id"]
        for location in locations
        if any(re.search(rf"\b{re.escape(name)}", text) for name in SPELLINGS.get(location["id"], [location["name"].lower()]))
    ]


def merge_floods(events: list[tuple[str, date, date, str]]) -> list[tuple[str, date, date, str]]:
    merged: list[tuple[str, date, date, str]] = []
    for site, start, end, source in sorted(events):
        if merged and merged[-1][0] == site and start - merged[-1][2] <= SAME_FLOOD_GAP:
            _, first, last, sources = merged[-1]
            names = sorted({*sources.split("+"), source})
            merged[-1] = (site, first, max(last, end), "+".join(names))
        else:
            merged.append((site, start, end, source))
    return merged


def dartmouth_floods(by_country: dict[str, list[dict]]) -> list[tuple[str, date, date, str]]:
    import shapefile

    archive = zipfile.ZipFile(io.BytesIO(hdx_file("global-active-archive-of-large-flood-events-dfo", ".zip")))
    parts = {name[-3:]: io.BytesIO(archive.read(name)) for name in archive.namelist() if name[-4:] in (".shp", ".dbf")}
    events = []
    for record in shapefile.Reader(**parts).records():
        start, end = record["Began"], record["Ended"]
        if not isinstance(start, date) or start.year < FIRST_YEAR:
            continue
        reported = {str(record[field] or "").strip() for field in ("Country__c", "Other", "Nations")}
        if "Sudan" in reported:
            reported.add("South Sudan")  # one country until 2011
        for country in reported & set(by_country):
            for site in named_sites(record["Detailed_L"] or "", by_country[country]):
                events.append((site, start, min(end or start, start + MAX_DURATION), "DFO"))
    return events


def cluster_reports(reports: list[tuple[date, date]]) -> list[tuple[date, date]]:
    """Floods that several news reports agree on."""
    groups: list[list[tuple[date, date]]] = []
    for report in sorted(reports):
        if groups and report[0] - groups[-1][-1][0] <= NEWS_GAP:
            groups[-1].append(report)
        else:
            groups.append([report])
    return [
        (group[0][0], min(max(end for _, end in group), group[0][0] + MAX_DURATION))
        for group in groups
        if len(group) >= NEWS_MIN_REPORTS
    ]


def news_floods(path: Path, locations: list[dict]) -> list[tuple[str, date, date, str]]:
    import numpy as np
    import pyarrow.parquet as parquet
    import shapely

    table = parquet.read_table(path, columns=["flood_start_date", "flood_end_date", "area_km2", "geometry"])
    shapes = shapely.from_wkb(table["geometry"].to_numpy())
    west, south, east, north = shapely.bounds(shapes).T
    small = table["area_km2"].to_numpy() < NEWS_MAX_AREA_KM2
    starts, ends = table["flood_start_date"].to_pylist(), table["flood_end_date"].to_pylist()
    events = []
    for location in locations:
        x, y = location["longitude"], location["latitude"]
        scale = np.array([111.3 * np.cos(np.radians(y)), 110.6])
        nearby = np.flatnonzero(small & (west < x + 1) & (east > x - 1) & (south < y + 1) & (north > y - 1))
        in_km = shapely.transform(shapes[nearby], lambda points: (points - [x, y]) * scale)
        close = nearby[shapely.distance(in_km, shapely.Point(0, 0)) <= NEWS_RADIUS_KM]
        reports = [(date.fromisoformat(starts[index]), date.fromisoformat(ends[index])) for index in close]
        events += [(location["id"], start, end, "Groundsource") for start, end in cluster_reports(reports)]
    return events


def glide_events(country: str) -> list[dict]:
    rows = csv.DictReader(io.StringIO(hdx_file(f"{ISO[country]}-glide-events", ".csv").decode("utf-8")))
    events = []
    for row in rows:
        try:
            start = date(int(row["year"]), int(row["month"]), max(1, int(row["day"] or 1)))
        except ValueError:
            continue
        if start.year >= FIRST_YEAR:
            events.append({**row, "start": start})
    return events


def drought_emergencies(starts: list[date]) -> list[date]:
    kept: list[date] = []
    for start in sorted(starts):
        if not kept or start - kept[-1] > SAME_DROUGHT_GAP:
            kept.append(start)
    return kept


def write_csv(name: str, header: list[str], rows: list) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    with (OUTPUT_DIR / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    print(f"{name}: {len(rows)} events")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groundsource", type=Path, help="use this copy instead of downloading 440 MB")
    args = parser.parse_args()
    by_country: dict[str, list[dict]] = {country: [] for country in ISO}
    for location in json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["locations"]:
        by_country[location["country"]].append(location)
    floods = dartmouth_floods(by_country)
    droughts = []
    for country, locations in by_country.items():
        events = glide_events(country)
        for event in events:
            if event["event"] in ("FL", "FF"):
                for site in named_sites(f"{event['comments']} {event['location']}", locations):
                    floods.append((site, event["start"], event["start"] + ASSUMED_DURATION, "GLIDE"))
        starts = [event["start"] for event in events if event["event"] == "DR"]
        droughts += [(country, start.strftime("%Y-%m")) for start in drought_emergencies(starts)]
    everywhere = [location for locations in by_country.values() for location in locations]
    if args.groundsource:
        floods += news_floods(args.groundsource, everywhere)
    else:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "groundsource.parquet"
            path.write_bytes(fetch(GROUNDSOURCE_URL))
            floods += news_floods(path, everywhere)
    write_csv("recorded_floods.csv", ["location_id", "start", "end", "source"], merge_floods(floods))
    write_csv("recorded_droughts.csv", ["country", "month"], droughts)


if __name__ == "__main__":
    main()
