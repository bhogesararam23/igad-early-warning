# Methodology

## Drought

Drought is a rainfall deficit relative to the local climate, not a high daily rainfall total. For each site (`scripts/analyze_climate.py`):

1. Daily precipitation is summed to calendar months.
2. For each calendar month, a gamma distribution is fitted to 1994–2023 totals, with a separate probability of zero rainfall. Fit uses the method of moments with the Thom approximation for shape. A month needs at least eight positive values, else the index is null.
3. SPI-1 uses the latest month. SPI-3 uses the latest three-month total, also fitted per calendar month on 1994–2023.
4. The normal CDF of the mixed zero-adjusted distribution gives a probability; the inverse normal gives the SPI value.
5. Classes follow common SPI practice:
   - SPI > -0.5: low
   - -1.0 < SPI ≤ -0.5: moderate
   - -1.5 < SPI ≤ -1.0: high
   - SPI ≤ -1.5: extreme

The drought class uses SPI-3 when present, else SPI-1. Consecutive dry days (days with precipitation under 1 mm) and 30-day and 90-day rainfall are reported as supporting indicators.

## Flood

A single regional rainfall threshold is misleading in the IGAD region. Lodwar and Kisumu do not share a climate. Flood watch therefore uses each site's own 1994–2023 distribution:

- latest daily rainfall divided by the local 99th percentile
- latest 3-day rainfall divided by the local 99th percentile
- latest river discharge divided by the local 99th percentile, when a GloFAS cell can be snapped to a channel and that cell's p99 is at least 10 m³/s

Each ratio is capped at 1.2 and divided by 1.2, giving a score from 0 to 1. The flood score is the maximum of the rain scores and the discharge score. The 95th and 90th percentiles are stored in `climatology` for reference but do not enter the score. Classes:

- score < 0.45: low
- 0.45–0.70: moderate
- 0.70–0.88: high
- ≥ 0.88: extreme

If a site has no usable river series, the latest discharge is stored as null and only rain counts.

## Combined status

The location status is the more severe of the drought and flood classes. Alerts are issued for moderate, high, and extreme drought or flood, stored once per site and snapshot date.

## Alert text

`backend/app/alerts/composer.py` builds text from the numbers and an action template per hazard and level. Examples of data in the text: SPI-3, 30-day rain, dry days for drought; daily rain, 3-day rain, and river name plus discharge for flood. No language model is used.

The stored assessment `explanation` in `backend/app/services/assessment.py` is shorter: SPI-3 value, flood score, and river name plus discharge when present.

## Limits

This is a monitoring and watch system built from open reanalysis and a global hydrological model. It is not a substitute for national meteorological services, river gauges, or official warnings. GloFAS cells can miss small rivers, and ERA5 rainfall is a 25 km product. NASA POWER and ERA5 are mixed across sites, so cross-site comparisons carry a source difference. No forecast, calibration, or event-based validation exists yet.
