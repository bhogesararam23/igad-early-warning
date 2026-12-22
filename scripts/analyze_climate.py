"""Compute climatology, drought indices, flood indicators, and a current snapshot."""

from __future__ import annotations

import csv
import gzip
import json
import math
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "data" / "catalog" / "locations.json"
CLIMATE_DIR = ROOT / "data" / "raw" / "climate"
DISCHARGE_DIR = ROOT / "data" / "raw" / "discharge"
PROCESSED_DIR = ROOT / "data" / "processed"
CLIMATOLOGY_START = date(1994, 1, 1)
CLIMATOLOGY_END = date(2023, 12, 31)


def read_csv_gz(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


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


def gamma_cdf(value: float, shape: float, scale: float) -> float:
    # Regularized lower gamma via series/continued fraction is heavy; use
    # a Wilson-Hilferty approximation that is stable for SPI work.
    if value <= 0:
        return 0.0
    x = value / scale
    # Wilson–Hilferty cube-root transform of a gamma variable.
    transformed = ((x / shape) ** (1 / 3) - (1 - 1 / (9 * shape))) / math.sqrt(1 / (9 * shape))
    return 0.5 * (1 + math.erf(transformed / math.sqrt(2)))


def spi_from_params(total: float, params: dict | None) -> float | None:
    if params is None:
        return None
    if total <= 0:
        probability = max(params["zero_probability"] / 2, 1e-6)
    else:
        cdf = gamma_cdf(total, params["shape"], params["scale"])
        probability = params["zero_probability"] + (1 - params["zero_probability"]) * cdf
    probability = min(max(probability, 1e-6), 1 - 1e-6)
    return inverse_normal(probability)


def inverse_normal(probability: float) -> float:
    # Acklam approximation of the inverse standard normal CDF.
    a = [
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    ]
    d = [
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    ]
    plow = 0.02425
    phigh = 1 - plow
    if probability < plow:
        q = math.sqrt(-2 * math.log(probability))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1
        )
    if probability > phigh:
        q = math.sqrt(-2 * math.log(1 - probability))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1
        )
    q = probability - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (
        ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1
    )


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


def rolling_sum(series: list[dict], field: str, window: int) -> list[float | None]:
    values = [item[field] for item in series]
    rolled: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < window:
            rolled.append(None)
            continue
        window_values = values[index + 1 - window : index + 1]
        if any(value is None for value in window_values):
            rolled.append(None)
        else:
            rolled.append(sum(window_values))
    return rolled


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
    if score < 0.45:
        return "low"
    if score < 0.7:
        return "moderate"
    if score < 0.88:
        return "high"
    return "extreme"


def consecutive_dry_days(rows: list[dict], threshold_mm: float = 1.0) -> int:
    streak = 0
    best = 0
    current = 0
    for row in rows:
        precip = to_float(row.get("precipitation_sum")) or 0.0
        if precip < threshold_mm:
            current += 1
            best = max(best, current)
        else:
            current = 0
        streak = current
    return streak if rows else 0


def recent_window(rows: list[dict], days: int) -> list[dict]:
    return rows[-days:] if len(rows) >= days else rows


def analyze_location(location: dict) -> dict:
    climate_rows = read_csv_gz(CLIMATE_DIR / f"{location['id']}.csv.gz")
    discharge_rows = read_csv_gz(DISCHARGE_DIR / f"{location['id']}.csv.gz")
    monthly = monthly_totals(climate_rows)
    climate_monthly = [
        item
        for item in monthly
        if CLIMATOLOGY_START <= date(item["year"], item["month"], 1) <= CLIMATOLOGY_END
    ]

    spi1_params = {}
    spi3_params = {}
    monthly_climatology = {}
    for month in range(1, 13):
        month_values = [item["precipitation_mm"] for item in climate_monthly if item["month"] == month]
        spi1_params[str(month)] = gamma_parameters(month_values)
        monthly_climatology[str(month)] = {
            "precipitation_mean_mm": round(mean(month_values), 2) if month_values else None,
            "precipitation_median_mm": round(median(month_values), 2) if month_values else None,
        }
    spi3_series = rolling_sum(monthly, "precipitation_mm", 3)
    spi3_climate_values: dict[int, list[float]] = defaultdict(list)
    for item, total in zip(monthly, spi3_series):
        if total is None:
            continue
        stamp = date(item["year"], item["month"], 1)
        if CLIMATOLOGY_START <= stamp <= CLIMATOLOGY_END:
            spi3_climate_values[item["month"]].append(total)
    for month in range(1, 13):
        spi3_params[str(month)] = gamma_parameters(spi3_climate_values[month])

    spi_series = []
    for item, spi3_total in zip(monthly, spi3_series):
        spi1 = spi_from_params(item["precipitation_mm"], spi1_params[str(item["month"])])
        spi3 = spi_from_params(spi3_total, spi3_params[str(item["month"])]) if spi3_total is not None else None
        spi_series.append(
            {
                "year": item["year"],
                "month": item["month"],
                "precipitation_mm": item["precipitation_mm"],
                "spi1": None if spi1 is None else round(spi1, 3),
                "spi3": None if spi3 is None else round(spi3, 3),
                "drought_level": drought_class(spi3 if spi3 is not None else spi1),
            }
        )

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

    discharge_values = [to_float(row.get("river_discharge")) for row in discharge_rows]
    climate_discharge = [
        to_float(row.get("river_discharge"))
        for row in discharge_rows
        if row.get("river_discharge") not in (None, "")
        and CLIMATOLOGY_START <= parse_day(row["date"]) <= CLIMATOLOGY_END
    ]
    climate_discharge = [value for value in climate_discharge if value is not None]

    latest_climate = climate_rows[-1] if climate_rows else None
    latest_discharge = next((row for row in reversed(discharge_rows) if to_float(row.get("river_discharge")) is not None), None)
    last_30 = recent_window(climate_rows, 30)
    last_90 = recent_window(climate_rows, 90)
    rain_30 = sum(to_float(row.get("precipitation_sum")) or 0.0 for row in last_30)
    rain_90 = sum(to_float(row.get("precipitation_sum")) or 0.0 for row in last_90)
    latest_month = spi_series[-1] if spi_series else None
    latest_daily_rain = daily_precip[-1] if daily_precip else 0.0
    latest_3day = rain_3day[-1] if rain_3day else 0.0
    rain_p95 = percentile(climate_daily, 0.95) or 0.0
    rain_p99 = percentile(climate_daily, 0.99) or 0.0
    rain3_p95 = percentile(climate_3day, 0.95) or 0.0
    rain3_p99 = percentile(climate_3day, 0.99) or 0.0
    discharge_p90 = percentile(climate_discharge, 0.90)
    discharge_p95 = percentile(climate_discharge, 0.95)
    discharge_p99 = percentile(climate_discharge, 0.99)
    latest_q = to_float(latest_discharge["river_discharge"]) if latest_discharge else None

    rain_score = 0.0
    if rain_p99 > 0:
        rain_score = max(rain_score, min(latest_daily_rain / rain_p99, 1.2) / 1.2)
    if rain3_p99 > 0:
        rain_score = max(rain_score, min(latest_3day / rain3_p99, 1.2) / 1.2)
    discharge_score = 0.0
    if latest_q is not None and discharge_p99:
        discharge_score = min(latest_q / discharge_p99, 1.2) / 1.2
    flood_score = max(rain_score, discharge_score)

    dry_days = consecutive_dry_days(climate_rows)
    drought_level = latest_month["drought_level"] if latest_month else "unknown"
    flood_level = flood_class(flood_score)
    overall = max(
        [drought_level, flood_level],
        key=lambda level: {"unknown": 0, "low": 1, "moderate": 2, "high": 3, "extreme": 4}[level],
    )

    daily_series = []
    discharge_by_date = {row["date"]: to_float(row.get("river_discharge")) for row in discharge_rows}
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
            "spi1_gamma": spi1_params,
            "spi3_gamma": spi3_params,
            "daily_rain_p95_mm": None if rain_p95 is None else round(rain_p95, 2),
            "daily_rain_p99_mm": None if rain_p99 is None else round(rain_p99, 2),
            "rain_3day_p95_mm": None if rain3_p95 is None else round(rain3_p95, 2),
            "rain_3day_p99_mm": None if rain3_p99 is None else round(rain3_p99, 2),
            "discharge_p90_m3s": None if discharge_p90 is None else round(discharge_p90, 3),
            "discharge_p95_m3s": None if discharge_p95 is None else round(discharge_p95, 3),
            "discharge_p99_m3s": None if discharge_p99 is None else round(discharge_p99, 3),
        },
        "latest": {
            "as_of": latest_climate["date"] if latest_climate else None,
            "precipitation_mm": latest_daily_rain,
            "rain_3day_mm": round(latest_3day, 2),
            "rain_30day_mm": round(rain_30, 2),
            "rain_90day_mm": round(rain_90, 2),
            "tmax_c": to_float(latest_climate.get("temperature_2m_max")) if latest_climate else None,
            "tmin_c": to_float(latest_climate.get("temperature_2m_min")) if latest_climate else None,
            "et0_mm": to_float(latest_climate.get("et0_fao_evapotranspiration")) if latest_climate else None,
            "river_discharge_m3s": latest_q,
            "river_discharge_date": latest_discharge["date"] if latest_discharge else None,
            "spi1": latest_month["spi1"] if latest_month else None,
            "spi3": latest_month["spi3"] if latest_month else None,
            "consecutive_dry_days": dry_days,
            "drought_level": drought_level,
            "flood_level": flood_level,
            "flood_score": round(flood_score, 3),
            "overall_level": overall,
        },
        "monthly": monthly,
        "spi": spi_series,
        "daily_recent": daily_series,
    }


def main() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "generated_on": date.today().isoformat(),
        "method": {
            "drought": "SPI-3 from monthly precipitation, gamma fit on the 1994-2023 climatology, WMO-style classes",
            "flood": "Location-specific daily and 3-day rainfall percentiles combined with river-discharge percentiles where GloFAS data exist",
        },
        "locations": [],
    }
    for location in catalog["locations"]:
        print(f"Analyzing {location['id']}...")
        result = analyze_location(location)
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
