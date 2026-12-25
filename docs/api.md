# API reference

Base URL in local development: `http://localhost:8000`. The frontend calls the same paths under `/api`, which Vite proxies to the API. Interactive docs are at `/docs` while the API runs.

![Interactive API documentation](images/api-docs.webp)

All endpoints are read-only and responses are JSON. Risk levels are `low`, `moderate`, `high`, `extreme`, or `unknown`.

## GET /

Service name and docs link.

```json
{ "name": "IGAD Early Warning API", "offline": true, "docs": "/docs" }
```

## GET /health

```json
{ "status": "ok", "offline": true, "locations": 34, "as_of": "2026-12-20" }
```

`as_of` is the date of the first site in the snapshot.

## GET /overview

Returns the snapshot date, the method text, risk counts over all sites, and one card per site. The card combines catalog fields with the latest stored assessment when one exists.

```json
{
  "generated_on": "2026-12-24",
  "method": { "drought": "...", "flood": "..." },
  "river_source_break": "2026-12-10",
  "counts": { "low": 19, "moderate": 11, "high": 3, "extreme": 1, "unknown": 0 },
  "locations": [
    {
      "id": "dj-djibouti", "name": "Djibouti", "country": "Djibouti",
      "region": "Djibouti Region", "latitude": 11.5721, "longitude": 43.1456,
      "livelihood": "urban-coastal", "river_name": null,
      "as_of": "2026-12-20", "drought_month": "2026-11", "spi3": -0.744,
      "drought_level": "moderate", "flood_level": "low", "overall_level": "moderate",
      "explanation": "Drought is classified from SPI-3 (-0.744) for the three months to 2026-11. ..."
    }
  ]
}
```

The full card also contains the other `latest` fields listed under the analysis response.

## GET /locations

All locations, ordered by country then name.

```json
[{ "id": "dj-djibouti", "name": "Djibouti", "country": "Djibouti",
   "latitude": 11.5721, "longitude": 43.1456, "region": "Djibouti Region",
   "livelihood": "urban-coastal", "river_name": null, "created_at": "..." }]
```

## GET /locations/{location_id}

One location in the same shape as the list item. Returns `404` when the id is unknown.

## GET /locations/{location_id}/analysis

Reads `data/processed/<id>/analysis.json` and the latest stored assessment. Returns `404` when the location or analysis file is missing.

```json
{
  "location": { "...": "location fields" },
  "latest": {
    "as_of": "2026-12-20", "precipitation_mm": 0.0, "rain_3day_mm": 0.2,
    "rain_30day_mm": 16.1, "rain_90day_mm": 76.1, "tmax_c": 29.0,
    "tmin_c": 22.9, "et0_mm": 4.63, "river_discharge_m3s": null,
    "river_discharge_date": null, "river_status": "no_series",
    "drought_month": "2026-11", "spi1": -0.705, "spi3": -0.744, "spi6": -1.448, "spi12": -1.055,
    "rain_3month_mm": 14.8, "rain_3month_normal_mm": 29.8,
    "vegetation_anomaly": null, "vegetation_percent": null, "vegetation_status": "no_data",
    "consecutive_dry_days": 4, "drought_level": "moderate",
    "flood_level": "low", "flood_score": 0.0, "overall_level": "moderate",
    "flood_confirmation": null, "area_rain_status": "ordinary", "area_rain_3day_mm": 0.0,
    "flood_outlook": "not_raised", "flood_outlook_from": "2026-12-24", "flood_outlook_until": "2026-12-28",
    "flood_outlook_score": 0.7087, "forecast_rain_mm": 4.0
  },
  "climatology": { "period": {}, "monthly": {}, "spi1_gamma": {}, "spi3_gamma": {}, "spi6_gamma": {}, "spi12_gamma": {}, "daily_rain_p95_mm": 0.0, "...": "..." },
  "monthly": [{ "year": 2024, "month": 1, "precipitation_mm": 0.0, "et0_mm": 0.0, "water_balance_mm": 0.0, "tmax_c": 0.0, "tmin_c": 0.0, "days": 31 }],
  "spi": [{ "year": 2024, "month": 1, "precipitation_mm": 0.0, "spi1": -0.2, "spi3": 0.1, "spi6": 0.0, "spi12": 0.2, "drought_level": "low" }],
  "daily_recent": [{ "date": "2026-12-20", "precipitation_mm": 0.0, "rain_3day_mm": 0.2, "tmax_c": 29.0, "tmin_c": 22.9, "et0_mm": 4.63, "river_discharge_m3s": null }],
  "assessment": { "id": 1, "location_id": "dj-djibouti", "...": "stored assessment" }
}
```

`monthly` and `spi` are cut to the last 36 entries. `monthly` comes from the daily source and `spi` from CHIRPS, so their rain totals differ. `vegetation_status` is `below`, `normal`, `above`, or `no_data`. `flood_confirmation` is `confirmed`, `not_confirmed`, `river`, `no_data`, or null when there is no flood warning. `area_rain_status` is `unusual`, `ordinary`, or `no_data`. `flood_outlook` is `raised`, `not_raised`, or `no_data`. The API does not check today's date, so ignore an outlook after `flood_outlook_until`. `daily_recent` holds up to 365 days. `assessment` is the stored SQLAlchemy row serialised by FastAPI; the schema `app/schemas/assessment.py` exists but this route does not use it as a response model.

## GET /alerts

Parameters:

- `skip` (default 0, minimum 0)
- `limit` (default 50, 1 to 200)
- `hazard_type` (optional): `drought` or `flood`
- `include_past` (default false): also return alerts from earlier snapshot dates. By default only alerts from each site's latest assessment are returned.

Returns alerts ordered newest first.

```json
[{ "id": 3, "location_id": "so-beledweyne", "hazard_type": "flood",
   "risk_level": "extreme", "generated_message": "Beledweyne, Somalia is under ...",
   "raw_context": { "location_id": "...", "assessment": {}, "generator": "local-template" },
   "created_at": "2026-12-23T10:00:00Z" }]
```

## GET /locations/{location_id}/alerts

Same shape and parameters as `/alerts` (without `hazard_type`), filtered to one site. Returns an empty list for an unknown site.

## GET /geo/countries

The offline IGAD and neighbour country polygons from `data/geo/igad_countries.geojson`. Each feature has `properties.name` and `properties.igad_member`.

## GET /sources

The contents of `data/catalog/sources.json`: runtime policy, climatology and observation periods, and source citations with licences.

## GET /validation

The contents of `data/processed/validation.json`: how past levels compare with recorded events. `flood`, `drought_vegetation`, and `drought_emergencies` share one shape.

```json
{
  "generated_on": "2026-12-25",
  "flood": {
    "events": 245, "ordinary_periods": 6122,
    "separation": 0.68, "separation_range": [0.65, 0.71],
    "levels": { "moderate": { "caught": 0.792, "ordinary": 0.525 }, "...": {} }
  },
  "flood_confirmation": {
    "developed_on": { "...": "floods before 2020, same shape" },
    "checked_on": {
      "events": 87, "ordinary_periods": 417,
      "confirmed": { "caught": 0.552, "ordinary": 0.273, "ratio": 2.02, "ratio_range": [1.58, 2.52] },
      "not_confirmed": { "...": "..." }
    }
  },
  "flood_outlook": {
    "chosen_on": { "...": "floods to 2019, same shape" },
    "checked_on": {
      "events": 56, "ordinary_periods": 331,
      "separation": 0.74, "separation_range": [0.68, 0.81],
      "current_separation": 0.6, "gain": 0.14, "gain_range": [0.06, 0.24],
      "raised": { "caught": 0.286, "ordinary": 0.112 }
    }
  },
  "drought_vegetation": {}, "drought_emergencies": {}
}
```

`caught` is the share of events at which the level was reached and `ordinary` the share of comparable periods without an event. `separation` is the chance that an event scores above an ordinary period, with a 95% range. In `flood_confirmation`, `ratio` is `caught` divided by `ordinary`. In `flood_outlook`, `current_separation` is the flood score on the same dates and `gain` the difference. [Methodology](methodology.md#validation) explains the comparisons.

## Errors

Unknown locations return `404` with `{"detail": "Location not found"}`. Missing processed files return `404` with the file error text.

## Known limits

CORS allows only local development ports by default; set `CORS_ORIGINS` to change that. Other API gaps are in [Status and known gaps](status.md#backend-and-operations-gaps).
