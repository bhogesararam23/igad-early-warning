"""Check past warning levels against recorded floods, droughts, and vegetation.

Writes data/processed/validation.json. Every comparison gives two shares: how
often a level was reached when something happened ("caught"), and how often it
was reached when nothing was recorded ("ordinary"). A useful level has a high
first number and a low second one.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

import analyze_climate as analyze

ROOT = Path(__file__).resolve().parents[1]
FLOODS_PATH = ROOT / "data" / "validation" / "recorded_floods.csv"
DROUGHTS_PATH = ROOT / "data" / "validation" / "recorded_droughts.csv"
OUTPUT_PATH = analyze.PROCESSED_DIR / "validation.json"
FLOOD_LEVELS = {
    "moderate": analyze.FLOOD_MODERATE,
    "high": analyze.FLOOD_HIGH,
    "extreme": analyze.FLOOD_EXTREME,
}
DROUGHT_LEVELS = {"moderate": 0.5, "high": 1.0, "extreme": 1.5}  # SPI below minus this
# Reported flood dates are approximate, so the window starts earlier.
DAYS_BEFORE = 7
DAYS_AFTER = 21
# Other years with a recorded flood this close to the same dates are not ordinary.
CLEAR_DAYS = 60
STRESSED_VEGETATION = -1.0
RESAMPLES = 1000


def read_events(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def separation(event: np.ndarray, ordinary: np.ndarray) -> float:
    """Chance that an event scores above an ordinary period. 0.5 is a coin toss."""
    ordered = np.sort(ordinary)
    below = np.searchsorted(ordered, event, "left")
    ties = np.searchsorted(ordered, event, "right") - below
    return float((below + ties / 2).mean() / len(ordered))


def compare(event: list[float], ordinary: list[float], levels: dict[str, float]) -> dict:
    hits, rest = np.array(event), np.array(ordinary)
    random = np.random.default_rng(0)
    spread = [separation(random.choice(hits, len(hits)), rest) for _ in range(RESAMPLES)]
    return {
        "events": len(hits),
        "ordinary_periods": len(rest),
        "separation": round(separation(hits, rest), 2),
        "separation_range": [round(float(value), 2) for value in np.percentile(spread, [2.5, 97.5])],
        "levels": {
            name: {
                "caught": round(float((hits >= limit).mean()), 3),
                "ordinary": round(float((rest >= limit).mean()), 3),
            }
            for name, limit in levels.items()
        },
    }


def flood_scores(location: dict, source_break: date | None) -> dict[date, float]:
    """The daily flood score the published method gives for the whole record."""
    rows = analyze.drop_unreported_days(analyze.read_csv_gz(analyze.CLIMATE_DIR / f"{location['id']}.csv.gz"))
    days = [analyze.parse_day(row["date"]) for row in rows]
    rain = np.array([analyze.to_float(row["precipitation_sum"]) or 0.0 for row in rows])
    known = np.array([day <= analyze.CLIMATOLOGY_END for day in days])

    def ranks(values: np.ndarray, history: np.ndarray) -> np.ndarray:
        return np.searchsorted(np.sort(history), values, "left") / len(history)

    three_day = np.convolve(rain, np.ones(3))[: len(rain)]
    score = np.zeros(len(rain))
    for totals in (rain, three_day):
        score = np.maximum(score, np.where(totals >= analyze.MIN_FLOOD_RAIN_MM, ranks(totals, totals[known]), 0))
    scores = dict(zip(days, score.tolist()))

    river = analyze.discharge_series(analyze.read_csv_gz(analyze.DISCHARGE_DIR / f"{location['id']}.csv.gz"))
    river = [(day, value) for day, value in river if not source_break or day < source_break]
    if river and analyze.river_status(river, river[-1][0]) == "used":
        values = np.array([value for _, value in river])
        history = values[[day <= analyze.CLIMATOLOGY_END for day, _ in river]]
        for (day, _), rank in zip(river, ranks(values, history)):
            if day in scores:
                scores[day] = max(scores[day], float(rank))
    return scores


def shifted(day: date, year: int) -> date:
    return date(year, day.month, min(day.day, 28) if day.month == 2 else day.day)


def window_peak(scores: dict[date, float], start: date, end: date) -> float | None:
    values = [scores.get(start + timedelta(days=offset)) for offset in range((end - start).days + 1)]
    values = [value for value in values if value is not None]
    return max(values) if values else None


def validate_floods(scores: dict[str, dict[date, float]], floods: list[dict]) -> dict:
    by_site = defaultdict(list)
    for flood in floods:
        by_site[flood["location_id"]].append((date.fromisoformat(flood["start"]), date.fromisoformat(flood["end"])))
    event, ordinary = [], []
    for site, periods in by_site.items():
        if site not in scores:
            continue
        for start, end in periods:
            length = min(end - start, timedelta(days=DAYS_AFTER))
            peak = window_peak(scores[site], start - timedelta(days=DAYS_BEFORE), start + length)
            if peak is None:
                continue
            event.append(peak)
            for year in range(analyze.CLIMATOLOGY_START.year, max(scores[site]).year):
                other = shifted(start, year)
                if any(abs((other - first).days) < CLEAR_DAYS for first, _ in periods):
                    continue
                peak = window_peak(scores[site], other - timedelta(days=DAYS_BEFORE), other + length)
                if peak is not None:
                    ordinary.append(peak)
    return compare(event, ordinary, FLOOD_LEVELS)


def validate_vegetation(spi: dict[str, dict], ndvi: dict[str, dict]) -> dict:
    """Does the drought index agree with how green the district was that month?"""
    event, ordinary = [], []
    for site, months in ndvi.items():
        for calendar_month in range(1, 13):
            values = {month: value for month, value in months.items() if month[1] == calendar_month}
            centre, spread = np.mean(list(values.values())), np.std(list(values.values()), ddof=1)
            for month, value in values.items():
                index = spi[site].get(month)
                if index is not None:
                    (event if (value - centre) / spread <= STRESSED_VEGETATION else ordinary).append(-index)
    return compare(event, ordinary, DROUGHT_LEVELS)


def validate_emergencies(spi: dict[str, dict], countries: dict[str, str], droughts: list[dict]) -> dict:
    """Was the country's driest half-year average low before a declared drought?"""
    event, ordinary = [], []
    for country in sorted(set(countries.values())):
        sites = [site for site in spi if countries[site] == country]
        months = sorted({month for site in sites for month in spi[site]})
        average = {
            month: float(np.mean([spi[site][month] for site in sites if spi[site].get(month) is not None]))
            for month in months
            if any(spi[site].get(month) is not None for site in sites)
        }
        declared = [tuple(int(part) for part in item["month"].split("-")) for item in droughts if item["country"] == country]
        near = {analyze.month_back(month, offset) for month in declared for offset in range(-6, 13)}
        for month in average:
            window = [average.get(analyze.month_back(month, offset)) for offset in range(6)]
            if None in window:
                continue
            if month in declared:
                event.append(-min(window))
            elif month not in near:
                ordinary.append(-min(window))
    return compare(event, ordinary, DROUGHT_LEVELS)


def main() -> None:
    locations = json.loads(analyze.CATALOG_PATH.read_text(encoding="utf-8"))["locations"]
    rivers = {
        location["id"]: analyze.discharge_series(
            analyze.read_csv_gz(analyze.DISCHARGE_DIR / f"{location['id']}.csv.gz")
        )
        for location in locations
    }
    source_break = analyze.find_source_break({key: series for key, series in rivers.items() if series})
    rain = analyze.read_monthly_table(analyze.RAINFALL_PATH)
    spi = {
        location["id"]: {
            (item["year"], item["month"]): item["spi3"] for item in analyze.drought_record(rain[location["id"]])[0]
        }
        for location in locations
    }
    floods = read_events(FLOODS_PATH)
    result = {
        "generated_on": date.today().isoformat(),
        "flood": validate_floods({item["id"]: flood_scores(item, source_break) for item in locations}, floods),
        "drought_vegetation": validate_vegetation(spi, analyze.read_monthly_table(analyze.VEGETATION_PATH)),
        "drought_emergencies": validate_emergencies(
            spi, {item["id"]: item["country"] for item in locations}, read_events(DROUGHTS_PATH)
        ),
    }
    OUTPUT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
