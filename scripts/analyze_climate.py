"""Compute climatology, drought indices, flood indicators, and a current snapshot."""

from __future__ import annotations

import csv
import gzip
import json
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean, median, stdev

from scipy.stats import gamma, norm

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
CLIMATE_DIR = ROOT / "data" / "raw" / "climate"
DISCHARGE_DIR = ROOT / "data" / "raw" / "discharge"
RAINFALL_PATH = ROOT / "data" / "raw" / "chirps_monthly.csv"
AREA_RAIN_PATH = ROOT / "data" / "raw" / "area_rain_daily.csv.gz"
FORECAST_PATH = ROOT / "data" / "raw" / "rain_forecast.csv.gz"
VEGETATION_PATH = ROOT / "data" / "raw" / "vegetation_monthly.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
CLIMATOLOGY_START = date(1994, 1, 1)
CLIMATOLOGY_END = date(2023, 12, 31)

# Flood classes are positions in the site's own 1994-2023 daily record.
FLOOD_MODERATE = 0.95
FLOOD_HIGH = 0.99
FLOOD_EXTREME = 0.999
# Rain below this is never a flood signal, even where it is locally rare.
MIN_FLOOD_RAIN_MM = 10.0
# A GloFAS cell whose p99 is below this is a dry or mismatched pixel.
MIN_RIVER_P99_M3S = 10.0
# Older river values are not treated as current.
MAX_RIVER_AGE_DAYS = 10
# Yearly peaks may not drift by more than this factor inside the climatology.
MAX_PEAK_DRIFT = 3.0
PEAK_DRIFT_YEARS = 10
# A one-day step of this factor in this share of rivers is a source change.
BREAK_FACTOR = 2.0
BREAK_SHARE = 0.5
# The new level must hold across this many values, so one bad day is not a break.
BREAK_WINDOW = 7

# The second rain source is a total that loses this share each day, so it covers fresh rain and wet ground.
AREA_RAIN_FADE = 0.5
# It confirms a flood warning when it was unusual on one of this many last days.
CONFIRM_DAYS = 3
# A total needs this many known days out of the last ten.
AREA_RAIN_WINDOW = 10
AREA_RAIN_KNOWN_DAYS = 8

# The flood outlook covers this many days from the forecast run.
OUTLOOK_DAYS = 5
# It is raised when forecast rain and wet ground together reach this share of past runs.
OUTLOOK_RAISED = 0.95
# Runs on these days of the month are the site's record. Other runs are only used for the outlook.
OUTLOOK_RUN_DAYS = (1, 6, 11, 16, 21, 26)
# About ten years of runs. With fewer, a rank says little and could raise a false outlook.
OUTLOOK_MIN_RUNS = 700

# SPI lengths in months. SPI-3 sets the drought level, the others give context.
SPI_MONTHS = (1, 3, 6, 12)
# Older drought results are not treated as current.
MAX_DROUGHT_AGE_DAYS = 62
# Vegetation this many standard deviations from normal counts as below or above.
VEGETATION_LIMIT = 0.5


def read_csv_gz(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_monthly_table(path: Path) -> dict[str, dict[tuple[int, int], float]]:
    """Monthly values by site, from a table with a row per month and a column per site."""
    series: dict[str, dict[tuple[int, int], float]] = defaultdict(dict)
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            year, month = row.pop("month").split("-")
            for site, text in row.items():
                value = to_float(text)
                if value is not None:
                    series[site][(int(year), int(month))] = value
    return dict(series)


def read_daily_table(path: Path) -> dict[str, list[tuple[date, float | None]]]:
    """Daily values by site, from a table with a row per day and a column per site."""
    series: dict[str, list[tuple[date, float | None]]] = defaultdict(list)
    for row in read_csv_gz(path):
        day = parse_day(row.pop("date"))
        for site, text in row.items():
            series[site].append((day, to_float(text)))
    return dict(series)


def to_float(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    if math.isnan(number):
        return None
    return number


def parse_day(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def gamma_parameters(values: list[float]) -> dict | None:
    positive = [value for value in values if value > 0]
    if len(positive) < 8:
        return None
    avg = mean(positive)
    log_avg = mean(math.log(value) for value in positive)
    a_stat = math.log(avg) - log_avg
    if a_stat <= 0:
        return None
    shape = (1 + math.sqrt(1 + 4 * a_stat / 3)) / (4 * a_stat)
    scale = avg / shape
    zeros = len(values) - len(positive)
    return {
        "shape": shape,
        "scale": scale,
        "zero_probability": zeros / len(values),
        "sample_size": len(values),
        "mean": avg,
    }


def spi_from_params(total: float, params: dict | None) -> float | None:
    if params is None:
        return None
    if total <= 0:
        probability = max(params["zero_probability"] / 2, 1e-6)
    else:
        cdf = float(gamma.cdf(total, a=params["shape"], scale=params["scale"]))
        probability = params["zero_probability"] + (1 - params["zero_probability"]) * cdf
    probability = min(max(probability, 1e-6), 1 - 1e-6)
    return float(norm.ppf(probability))


def monthly_totals(rows: list[dict]) -> list[dict]:
    buckets: dict[tuple[int, int], dict] = {}
    for row in rows:
        day = parse_day(row["date"])
        key = (day.year, day.month)
        bucket = buckets.setdefault(
            key,
            {"year": day.year, "month": day.month, "precipitation_mm": 0.0, "et0_mm": 0.0, "tmax": [], "tmin": [], "days": 0},
        )
        precip = to_float(row.get("precipitation_sum")) or 0.0
        et0 = to_float(row.get("et0_fao_evapotranspiration")) or 0.0
        bucket["precipitation_mm"] += precip
        bucket["et0_mm"] += et0
        tmax = to_float(row.get("temperature_2m_max"))
        tmin = to_float(row.get("temperature_2m_min"))
        if tmax is not None:
            bucket["tmax"].append(tmax)
        if tmin is not None:
            bucket["tmin"].append(tmin)
        bucket["days"] += 1
    series = []
    for key in sorted(buckets):
        bucket = buckets[key]
        series.append(
            {
                "year": bucket["year"],
                "month": bucket["month"],
                "precipitation_mm": round(bucket["precipitation_mm"], 2),
                "et0_mm": round(bucket["et0_mm"], 2),
                "water_balance_mm": round(bucket["precipitation_mm"] - bucket["et0_mm"], 2),
                "tmax_c": round(mean(bucket["tmax"]), 2) if bucket["tmax"] else None,
                "tmin_c": round(mean(bucket["tmin"]), 2) if bucket["tmin"] else None,
                "days": bucket["days"],
            }
        )
    return series


def month_back(month: tuple[int, int], count: int) -> tuple[int, int]:
    index = month[0] * 12 + month[1] - 1 - count
    return index // 12, index % 12 + 1


def in_climatology(month: tuple[int, int]) -> bool:
    return CLIMATOLOGY_START.year <= month[0] <= CLIMATOLOGY_END.year


def accumulated(rain: dict[tuple[int, int], float], month: tuple[int, int], length: int) -> float | None:
    """Rain over the given number of months ending with this one, if all are known."""
    values = [rain.get(month_back(month, count)) for count in range(length)]
    return None if any(value is None for value in values) else sum(values)


def drought_record(rain: dict[tuple[int, int], float]) -> tuple[list[dict], dict]:
    """SPI for every complete month since 1994, and the fitted distributions."""
    totals = {length: {month: accumulated(rain, month, length) for month in rain} for length in SPI_MONTHS}
    fits = {
        f"spi{length}_gamma": {
            str(calendar_month): gamma_parameters(
                [
                    total
                    for month, total in totals[length].items()
                    if total is not None and month[1] == calendar_month and in_climatology(month)
                ]
            )
            for calendar_month in range(1, 13)
        }
        for length in SPI_MONTHS
    }
    series = []
    for month in sorted(rain):
        if month[0] < CLIMATOLOGY_START.year:
            continue
        item = {"year": month[0], "month": month[1], "precipitation_mm": rain[month]}
        for length in SPI_MONTHS:
            total = totals[length][month]
            spi = None if total is None else spi_from_params(total, fits[f"spi{length}_gamma"][str(month[1])])
            item[f"spi{length}"] = None if spi is None else round(spi, 3)
        item["drought_level"] = drought_class(item["spi3"])
        series.append(item)
    return series, fits


def drought_summary(rain: dict[tuple[int, int], float], series: list[dict], as_of: date) -> dict:
    """Latest drought values. The level is unknown when rainfall data is too old."""
    latest = series[-1] if series else None
    if latest:
        year, month = month_back((latest["year"], latest["month"]), -1)
        if as_of - date(year, month, 1) > timedelta(days=MAX_DROUGHT_AGE_DAYS):
            latest = None
    if latest is None:
        return {
            "drought_month": None,
            **{f"spi{length}": None for length in SPI_MONTHS},
            "rain_3month_mm": None,
            "rain_3month_normal_mm": None,
            "drought_level": "unknown",
        }
    key = (latest["year"], latest["month"])
    total = accumulated(rain, key, 3)
    usual = [accumulated(rain, month, 3) for month in rain if month[1] == key[1] and in_climatology(month)]
    usual = [value for value in usual if value is not None]
    return {
        "drought_month": f"{key[0]}-{key[1]:02d}",
        **{f"spi{length}": latest[f"spi{length}"] for length in SPI_MONTHS},
        "rain_3month_mm": None if total is None else round(total, 1),
        "rain_3month_normal_mm": round(median(usual), 1) if usual else None,
        "drought_level": latest["drought_level"],
    }


def vegetation_summary(ndvi: dict[tuple[int, int], float], month: str | None) -> dict:
    """How green the district is in the drought month, compared with other years.

    This is a second opinion from a different satellite. It never sets a level.
    """
    summary = {"vegetation_anomaly": None, "vegetation_percent": None, "vegetation_status": "no_data"}
    if month is None:
        return summary
    key = (int(month[:4]), int(month[5:]))
    usual = [value for item, value in ndvi.items() if item[1] == key[1] and item[0] <= CLIMATOLOGY_END.year]
    if key not in ndvi or len(usual) < 15 or stdev(usual) == 0:
        return summary
    anomaly = (ndvi[key] - mean(usual)) / stdev(usual)
    status = "normal"
    if anomaly <= -VEGETATION_LIMIT:
        status = "below"
    elif anomaly >= VEGETATION_LIMIT:
        status = "above"
    return {
        "vegetation_anomaly": round(anomaly, 2),
        "vegetation_percent": round(100 * ndvi[key] / mean(usual)),
        "vegetation_status": status,
    }


def drought_class(spi: float | None) -> str:
    if spi is None:
        return "unknown"
    if spi > -0.5:
        return "low"
    if spi > -1.0:
        return "moderate"
    if spi > -1.5:
        return "high"
    return "extreme"


def flood_class(score: float) -> str:
    """Class for a percentile rank between 0 and 1."""
    if score < FLOOD_MODERATE:
        return "low"
    if score < FLOOD_HIGH:
        return "moderate"
    if score < FLOOD_EXTREME:
        return "high"
    return "extreme"


def percentile_rank(value: float, history: list[float]) -> float:
    """Share of historical days with a lower value."""
    if not history:
        return 0.0
    return sum(1 for item in history if item < value) / len(history)


def rain_rank(total: float, history: list[float]) -> float:
    return percentile_rank(total, history) if total >= MIN_FLOOD_RAIN_MM else 0.0


def fading_totals(series: list[tuple[date, float | None]]) -> dict[date, float]:
    """Running rain total that halves each day. Days without a value or with too little data before them are left out."""
    totals: dict[date, float] = {}
    total = 0.0
    known: dict[date, bool] = {}
    for day, value in series:
        total = total * AREA_RAIN_FADE + (value or 0.0)
        known[day] = value is not None
        if value is not None and sum(known.get(day - timedelta(days=back), False) for back in range(AREA_RAIN_WINDOW)) >= AREA_RAIN_KNOWN_DAYS:
            totals[day] = total
    return totals


def area_rain_limit(totals: dict[date, float]) -> float | None:
    """Total from which the rain around the site counts as unusual there."""
    limit = percentile([value for day, value in totals.items() if CLIMATOLOGY_START <= day <= CLIMATOLOGY_END], FLOOD_MODERATE)
    return None if limit is None else max(limit, MIN_FLOOD_RAIN_MM)


def area_rain_status(totals: dict[date, float], limit: float | None, as_of: date) -> str:
    """Whether the second source saw unusual rain in the last days: unusual, ordinary, or no_data."""
    recent = [totals.get(as_of - timedelta(days=back)) for back in range(CONFIRM_DAYS)]
    if limit is None:
        return "no_data"
    if any(value is not None and value >= limit for value in recent):
        return "unusual"
    # A missing day may be the one with the rain, so it must not make a warning look doubtful.
    return "no_data" if None in recent else "ordinary"


def flood_confirmation(rain_score: float, discharge_score: float, area_status: str) -> str | None:
    """How far a flood warning can be trusted. It never changes the level."""
    level = flood_class(max(rain_score, discharge_score))
    if level == "low":
        return None
    if flood_class(rain_score) != level:
        return "river"
    return {"unusual": "confirmed", "ordinary": "not_confirmed"}.get(area_status, "no_data")


def outlook_amounts(forecast: list[tuple[date, float | None]], totals: dict[date, float]) -> dict[date, float]:
    """Forecast rain plus the fading rain total of the day before, for each run that has both."""
    amounts = {}
    for day, rain in forecast:
        wet = totals.get(day - timedelta(days=1))
        if rain is not None and wet is not None:
            amounts[day] = rain + wet
    return amounts


def outlook_scores(amounts: dict[date, float]) -> dict[date, float]:
    """Share of the site's past runs with a lower amount."""
    history = [value for day, value in amounts.items() if day <= CLIMATOLOGY_END and day.day in OUTLOOK_RUN_DAYS]
    if len(history) < OUTLOOK_MIN_RUNS:
        return {}
    return {day: percentile_rank(value, history) for day, value in amounts.items()}


def flood_outlook(forecast: list[tuple[date, float | None]], totals: dict[date, float], as_of: date) -> dict:
    """Whether the coming days look unusually wet on ground that may already be wet. It never changes a level."""
    result = {
        "flood_outlook": "no_data",
        "flood_outlook_from": None,
        "flood_outlook_until": None,
        "flood_outlook_score": None,
        "forecast_rain_mm": None,
    }
    if not forecast:
        return result
    run, rain = forecast[-1]
    until = run + timedelta(days=OUTLOOK_DAYS - 1)
    amounts = outlook_amounts(forecast, totals)
    score = outlook_scores(amounts).get(run)
    if score is None or until <= as_of:
        return result
    raised = score >= OUTLOOK_RAISED and amounts[run] >= MIN_FLOOD_RAIN_MM
    return {
        "flood_outlook": "raised" if raised else "not_raised",
        "flood_outlook_from": run.isoformat(),
        "flood_outlook_until": until.isoformat(),
        "flood_outlook_score": round(score, 4),
        "forecast_rain_mm": round(rain, 1),
    }


def drop_unreported_days(rows: list[dict]) -> list[dict]:
    """Remove trailing days without rainfall, so a data delay is not read as dry."""
    end = len(rows)
    while end and to_float(rows[end - 1].get("precipitation_sum")) is None:
        end -= 1
    return rows[:end]


def discharge_series(rows: list[dict]) -> list[tuple[date, float]]:
    pairs = ((parse_day(row["date"]), to_float(row.get("river_discharge"))) for row in rows)
    return [(day, value) for day, value in pairs if value is not None]


def is_step(before: float, after: float) -> bool:
    low, high = sorted((before, after))
    return high >= MIN_RIVER_P99_M3S and high >= BREAK_FACTOR * low


def find_source_break(series_by_site: dict[str, list[tuple[date, float]]]) -> date | None:
    """First day after the climatology on which most rivers step together.

    Separate basins do not halve or double on the same day. When they do, the
    upstream model changed and later values do not match the climatology. A step
    too recent to confirm counts as a break until later data shows otherwise.
    """
    if len(series_by_site) < 4:
        return None
    steps: dict[date, int] = defaultdict(int)
    for series in series_by_site.values():
        for index in range(1, len(series)):
            (previous_day, before), (day, after) = series[index - 1], series[index]
            if day <= CLIMATOLOGY_END or day - previous_day != timedelta(days=1):
                continue
            if not is_step(before, after):
                continue
            level_before = median(value for _, value in series[max(0, index - BREAK_WINDOW) : index])
            level_after = median(value for _, value in series[index : index + BREAK_WINDOW])
            if is_step(level_before, level_after):
                steps[day] += 1
    breaks = [day for day, count in steps.items() if count >= BREAK_SHARE * len(series_by_site)]
    return min(breaks) if breaks else None


def river_status(series: list[tuple[date, float]], as_of: date | None) -> str:
    """Whether a river series can support a flood class: used, or why not."""
    climate = [(day, value) for day, value in series if CLIMATOLOGY_START <= day <= CLIMATOLOGY_END]
    if not climate:
        return "no_series"
    if percentile([value for _, value in climate], 0.99) < MIN_RIVER_P99_M3S:
        return "weak_channel"
    peaks: dict[int, float] = defaultdict(float)
    for day, value in climate:
        peaks[day.year] = max(peaks[day.year], value)
    years = sorted(peaks)
    if len(years) >= 2 * PEAK_DRIFT_YEARS:
        early = median(peaks[year] for year in years[:PEAK_DRIFT_YEARS])
        late = median(peaks[year] for year in years[-PEAK_DRIFT_YEARS:])
        if max(early, late) > MAX_PEAK_DRIFT * min(early, late):
            return "unstable_record"
    if as_of is None or as_of - series[-1][0] > timedelta(days=MAX_RIVER_AGE_DAYS):
        return "stale"
    return "used"


def consecutive_dry_days(rows: list[dict], threshold_mm: float = 1.0) -> int:
    """Length of the dry streak that is still running on the last day."""
    streak = 0
    for row in reversed(rows):
        if (to_float(row.get("precipitation_sum")) or 0.0) >= threshold_mm:
            break
        streak += 1
    return streak


def recent_window(rows: list[dict], days: int) -> list[dict]:
    return rows[-days:] if len(rows) >= days else rows


def analyze_location(
    location: dict,
    rain: dict,
    ndvi: dict | None = None,
    source_break: date | None = None,
    area_rain: list[tuple[date, float | None]] | None = None,
    forecast: list[tuple[date, float | None]] | None = None,
) -> dict:
    climate_rows = drop_unreported_days(read_csv_gz(CLIMATE_DIR / f"{location['id']}.csv.gz"))
    if not climate_rows:
        raise ValueError(f"No rainfall for {location['id']}. Fix or remove its climate file.")
    discharge_rows = read_csv_gz(DISCHARGE_DIR / f"{location['id']}.csv.gz")
    as_of = parse_day(climate_rows[-1]["date"])
    spi_series, spi_fits = drought_record(rain)
    drought = drought_summary(rain, spi_series, as_of)
    monthly_climatology = {}
    for month in range(1, 13):
        values = [value for key, value in rain.items() if key[1] == month and in_climatology(key)]
        monthly_climatology[str(month)] = {
            "precipitation_mean_mm": round(mean(values), 2) if values else None,
            "precipitation_median_mm": round(median(values), 2) if values else None,
        }

    daily_precip = [to_float(row.get("precipitation_sum")) or 0.0 for row in climate_rows]
    climate_daily = [
        to_float(row.get("precipitation_sum")) or 0.0
        for row in climate_rows
        if CLIMATOLOGY_START <= parse_day(row["date"]) <= CLIMATOLOGY_END
    ]
    rain_3day = []
    for index in range(len(daily_precip)):
        rain_3day.append(sum(daily_precip[max(0, index - 2) : index + 1]))
    climate_3day = []
    climate_index_rows = [
        row for row in climate_rows if CLIMATOLOGY_START <= parse_day(row["date"]) <= CLIMATOLOGY_END
    ]
    climate_daily_precip = [to_float(row.get("precipitation_sum")) or 0.0 for row in climate_index_rows]
    for index in range(len(climate_daily_precip)):
        climate_3day.append(sum(climate_daily_precip[max(0, index - 2) : index + 1]))

    river = [(day, value) for day, value in discharge_series(discharge_rows) if not source_break or day < source_break]
    climate_discharge = [value for day, value in river if CLIMATOLOGY_START <= day <= CLIMATOLOGY_END]

    latest_climate = climate_rows[-1]
    last_30 = recent_window(climate_rows, 30)
    last_90 = recent_window(climate_rows, 90)
    rain_30 = sum(to_float(row.get("precipitation_sum")) or 0.0 for row in last_30)
    rain_90 = sum(to_float(row.get("precipitation_sum")) or 0.0 for row in last_90)
    latest_daily_rain = daily_precip[-1] if daily_precip else 0.0
    latest_3day = rain_3day[-1] if rain_3day else 0.0
    rain_p95 = percentile(climate_daily, 0.95) or 0.0
    rain_p99 = percentile(climate_daily, 0.99) or 0.0
    rain3_p95 = percentile(climate_3day, 0.95) or 0.0
    rain3_p99 = percentile(climate_3day, 0.99) or 0.0
    discharge_p90 = percentile(climate_discharge, 0.90)
    discharge_p95 = percentile(climate_discharge, 0.95)
    discharge_p99 = percentile(climate_discharge, 0.99)
    status = river_status(river, as_of)
    latest_river = river[-1] if status == "used" else None

    rain_score = max(rain_rank(latest_daily_rain, climate_daily), rain_rank(latest_3day, climate_3day))
    discharge_score = percentile_rank(latest_river[1], climate_discharge) if latest_river else 0.0
    flood_score = max(rain_score, discharge_score)

    area_totals = fading_totals(area_rain or [])
    area_status = area_rain_status(area_totals, area_rain_limit(area_totals), as_of)
    area_3day = [value for day, value in area_rain or [] if timedelta(0) <= as_of - day < timedelta(days=3)]

    dry_days = consecutive_dry_days(climate_rows)
    drought_level = drought["drought_level"]
    flood_level = flood_class(flood_score)
    overall = max(
        [drought_level, flood_level],
        key=lambda level: {"unknown": 0, "low": 1, "moderate": 2, "high": 3, "extreme": 4}[level],
    )

    daily_series = []
    # Unusable rivers are left out of the chart too; a stale one is still real.
    shown_river = river if status in ("used", "stale") else []
    discharge_by_date = {day.isoformat(): value for day, value in shown_river}
    for index, row in enumerate(climate_rows[-365:]):
        absolute_index = len(climate_rows) - min(365, len(climate_rows)) + index
        daily_series.append(
            {
                "date": row["date"],
                "precipitation_mm": to_float(row.get("precipitation_sum")),
                "rain_3day_mm": round(rain_3day[absolute_index], 2),
                "tmax_c": to_float(row.get("temperature_2m_max")),
                "tmin_c": to_float(row.get("temperature_2m_min")),
                "et0_mm": to_float(row.get("et0_fao_evapotranspiration")),
                "river_discharge_m3s": discharge_by_date.get(row["date"]),
            }
        )

    return {
        "location_id": location["id"],
        "climatology": {
            "period": {"start": CLIMATOLOGY_START.isoformat(), "end": CLIMATOLOGY_END.isoformat()},
            "monthly": monthly_climatology,
            **spi_fits,
            "daily_rain_p95_mm": None if rain_p95 is None else round(rain_p95, 2),
            "daily_rain_p99_mm": None if rain_p99 is None else round(rain_p99, 2),
            "rain_3day_p95_mm": None if rain3_p95 is None else round(rain3_p95, 2),
            "rain_3day_p99_mm": None if rain3_p99 is None else round(rain3_p99, 2),
            "discharge_p90_m3s": None if discharge_p90 is None else round(discharge_p90, 3),
            "discharge_p95_m3s": None if discharge_p95 is None else round(discharge_p95, 3),
            "discharge_p99_m3s": None if discharge_p99 is None else round(discharge_p99, 3),
        },
        "latest": {
            "as_of": latest_climate["date"],
            "precipitation_mm": latest_daily_rain,
            "rain_3day_mm": round(latest_3day, 2),
            "rain_30day_mm": round(rain_30, 2),
            "rain_90day_mm": round(rain_90, 2),
            "tmax_c": to_float(latest_climate.get("temperature_2m_max")),
            "tmin_c": to_float(latest_climate.get("temperature_2m_min")),
            "et0_mm": to_float(latest_climate.get("et0_fao_evapotranspiration")),
            "river_discharge_m3s": latest_river[1] if latest_river else None,
            "river_discharge_date": latest_river[0].isoformat() if latest_river else None,
            "river_status": status,
            "consecutive_dry_days": dry_days,
            **drought,
            **vegetation_summary(ndvi or {}, drought["drought_month"]),
            "flood_level": flood_level,
            "flood_score": round(flood_score, 4),
            "flood_confirmation": flood_confirmation(rain_score, discharge_score, area_status),
            "area_rain_status": area_status,
            "area_rain_3day_mm": round(sum(area_3day), 1) if len(area_3day) == 3 and None not in area_3day else None,
            **flood_outlook(forecast or [], area_totals, as_of),
            "overall_level": overall,
        },
        "monthly": monthly_totals(climate_rows),
        "spi": spi_series,
        "daily_recent": daily_series,
    }


def main() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "generated_on": date.today().isoformat(),
        "method": {
            "drought": "SPI-3 from complete months of CHIRPS v3 rainfall, gamma fit on the 1994-2023 climatology, WMO-style classes",
            "flood": "Percentile rank of daily rain, 3-day rain, and river discharge in the site's own 1994-2023 record; moderate from the 95th, high from the 99th, extreme from the 99.9th percentile",
            "flood_confirmation": "Second rain source, NOAA ARC2 within 100 km, unusual in the last 3 days; never changes a level",
            "flood_outlook": "NOAA GEFS five-day rain within 50 km plus ARC2 wetness, raised from the 95th percentile of past runs; never changes a level",
        },
        "locations": [],
    }
    rain = read_monthly_table(RAINFALL_PATH)
    vegetation = read_monthly_table(VEGETATION_PATH)
    area_rain = read_daily_table(AREA_RAIN_PATH)
    forecast = read_daily_table(FORECAST_PATH)
    rivers = {
        location["id"]: discharge_series(read_csv_gz(DISCHARGE_DIR / f"{location['id']}.csv.gz"))
        for location in catalog["locations"]
    }
    source_break = find_source_break({key: series for key, series in rivers.items() if series})
    if source_break:
        print(f"River source break on {source_break}; later discharge is ignored")
    snapshot["river_source_break"] = source_break.isoformat() if source_break else None
    results = {}
    for location in catalog["locations"]:
        print(f"Analyzing {location['id']}...")
        results[location["id"]] = analyze_location(
            location,
            rain.get(location["id"], {}),
            vegetation.get(location["id"]),
            source_break,
            area_rain.get(location["id"]),
            forecast.get(location["id"]),
        )
    # Write only once every site has succeeded, so a failure leaves the old results intact.
    for location in catalog["locations"]:
        result = results[location["id"]]
        location_dir = PROCESSED_DIR / location["id"]
        location_dir.mkdir(parents=True, exist_ok=True)
        (location_dir / "analysis.json").write_text(json.dumps(result), encoding="utf-8")
        snapshot["locations"].append(
            {
                **{key: location[key] for key in ("id", "name", "country", "region", "latitude", "longitude", "livelihood")},
                "river_name": location.get("river_name"),
                **result["latest"],
            }
        )
    (PROCESSED_DIR / "snapshot.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    print(f"Wrote snapshot for {len(snapshot['locations'])} locations")


if __name__ == "__main__":
    main()
