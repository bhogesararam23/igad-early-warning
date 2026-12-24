# Methodology

## Drought

Drought is a rainfall deficit relative to the local climate, not a high daily rainfall total. For each site (`scripts/analyze_climate.py`):

1. Daily precipitation is summed to calendar months.
2. For each calendar month, a gamma distribution is fitted to 1994–2023 totals, with a separate probability of zero rainfall. Fit uses the method of moments with the Thom approximation for shape. A month needs at least eight positive values, else the index is null.
3. SPI-1 uses the latest month. SPI-3 uses the latest three-month total, also fitted per calendar month on 1994–2023.
4. A month that is not finished yet is compared with the same days in earlier years. With data to 15 December, SPI-1 compares 1–15 December with 1–15 December of 1994–2023, and SPI-3 adds the two full months before it on both sides. Comparing half a month with full months would make every site look too dry. The fit used is stored in `climatology.month_to_date`.
5. The normal CDF of the mixed zero-adjusted distribution gives a probability; the inverse normal gives the SPI value.
6. Classes follow common SPI practice:
   - SPI > -0.5: low
   - -1.0 < SPI ≤ -0.5: moderate
   - -1.5 < SPI ≤ -1.0: high
   - SPI ≤ -1.5: extreme

The drought class uses SPI-3 when present, else SPI-1. Consecutive dry days (days with precipitation under 1 mm) and 30-day and 90-day rainfall are reported as supporting indicators. Days at the end of a series without a rainfall value are dropped, so a reporting delay is not read as dry weather.

## Flood

A single regional rainfall threshold is misleading in the IGAD region. Lodwar and Kisumu do not share a climate. Flood watch therefore uses each site's own 1994–2023 distribution:

- latest daily rainfall
- latest 3-day rainfall
- latest river discharge, when the river series passes the checks below

Each value gets a percentile rank: the share of days in the site's 1994–2023 record (1997–2023 for rivers) with a lower value. The flood score is the highest of the three ranks. Rainfall below 10 mm gets a score of 0, because in a desert even light rain is locally rare. Classes:

- score < 0.95: low
- 0.95–0.99: moderate (for one measure, among the top 18 days of a year)
- 0.99–0.999: high (among the top 4 days of a year)
- ≥ 0.999: extreme (about one day in three years)

Ranks are used instead of a ratio to the 99th percentile. A large steady river such as the White Nile carries more than half of its 99th percentile on an ordinary day, so a ratio reported a flood watch on up to half of all days.

### River checks

`river_status` in the analysis records whether discharge was used:

| Value | Meaning |
| --- | --- |
| `used` | Discharge counts toward the flood score. |
| `no_series` | The site has no river series. |
| `weak_channel` | The 99th percentile is below 10 m³/s, so the cell is not a real channel. |
| `unstable_record` | Median yearly peaks of the first and last ten climatology years differ by more than a factor of 3. Wau is excluded for this reason. |
| `stale` | The last valid value is more than 10 days older than the climate data. |

The upstream service can change its model run without notice. On 2026-12-10, 11 of 13 rivers dropped on the same day, Juba from 3220 to 1296 m³/s and Khartoum from 4720 to 633 m³/s. Separate basins do not do that, and the new values do not match the climatology. The script therefore looks for a day after the climatology on which at least half of the rivers change by a factor of 2 or more, and ignores all discharge from that day on. The new level must hold over a week of values, so a single bad day or a gap in the archive does not count. A step on the newest days is treated as a break until later data disproves it. The date is stored as `river_source_break` in the snapshot. No other day since 1997 has more than two rivers changing like that.

If a river is not used, the latest discharge is null and only rain counts.

### How often each level occurs

Applying the current rules to 1994–2023 gives these averages:

| Level | Flood, rain-only sites (22) | Flood, river sites (12) | Drought, all sites (34) |
| --- | --- | --- | --- |
| Moderate | 4.4% of days | 7.4% of days | 15.5% of months |
| High | 1.4% of days | 2.2% of days | 9.8% of months |
| Extreme | 0.2% of days | 0.2% of days | 6.3% of months |

River sites reach a flood level more often because they have three measures instead of two. These figures describe rarity in the same record that sets the limits. They are not evidence that the levels match real disasters.

## Combined status

The location status is the more severe of the drought and flood classes. Alerts are issued for moderate, high, and extreme drought or flood, stored once per site and snapshot date. If a correction changes the result for a stored date, the assessment and its alerts are replaced. The API lists only alerts from each site's latest assessment unless past alerts are requested.

## Alert text

`backend/app/alerts/composer.py` builds text from the numbers and an action template per hazard and level. Examples of data in the text: SPI-3, 30-day rain, dry days for drought; daily rain, 3-day rain, and river name plus discharge for flood. No language model is used.

The stored assessment `explanation` in `backend/app/services/assessment.py` is shorter: SPI-3 value (or SPI-1 when SPI-3 is missing), flood score, and river name plus discharge and its date when used.

## Limits

This is a monitoring and watch system built from open reanalysis and a global hydrological model. It is not a substitute for national meteorological services, river gauges, or official warnings. GloFAS cells can miss small rivers, and ERA5 rainfall is a 25 km product. NASA POWER and ERA5 are mixed across sites, so cross-site comparisons carry a source difference. No forecast, calibration, or event-based validation exists yet.
