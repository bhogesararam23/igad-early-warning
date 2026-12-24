# Methodology

## Drought

Drought is a rainfall deficit relative to the local climate, not a high daily rainfall total. For each site (`scripts/analyze_climate.py`):

1. Monthly rain comes from CHIRPS v3, averaged over the 5 × 5 cells (about 28 km) around the site. Only complete months are used.
2. Rain is added up over the last 1, 3, 6, and 12 months. If a month is missing, no total is made from it.
3. For each calendar month and length, a gamma distribution is fitted to the 1994–2023 totals, with a separate probability of zero rainfall. Fit uses the method of moments with the Thom approximation for shape. It needs at least eight positive values, else the index is null.
4. The normal CDF of the mixed zero-adjusted distribution gives a probability; the inverse normal gives the SPI value.
5. The drought level uses SPI-3. SPI-1, SPI-6, and SPI-12 are reported for context.
6. Classes follow common SPI practice:
   - SPI > -0.5: low
   - -1.0 < SPI ≤ -0.5: moderate
   - -1.5 < SPI ≤ -1.0: high
   - SPI ≤ -1.5: extreme

If the newest complete month ended more than two months before the latest daily data, the drought level is `unknown`. Consecutive dry days (days with precipitation under 1 mm) come from the daily source and are reported as supporting information. Days at the end of a daily series without a rainfall value are dropped, so a reporting delay is not read as dry weather.

### Why CHIRPS

Drought first used the same daily files as the flood level. Those files drift: yearly rain changes a lot between 1994–2003 and 2018–2025, in ways other sources do not show. Both sources were scored with identical rules:

| Test | Earlier source (ERA5 and NASA POWER) | CHIRPS v3 |
| --- | --- | --- |
| Sites where yearly rain changed by more than 1.5 times | 11 of 34 | 1 of 34 |
| Mean correlation of SPI-3 with vegetation, 29 sites | 0.42 | 0.49 |
| Separation of stressed from normal vegetation | 0.72 | 0.77 |
| Separation of declared drought emergencies | 0.61 | 0.62 |

CHIRPS is better or equal on every test. It is closer to vegetation at 19 of the 29 sites, so not at every site, and the correlation gain is borderline by a paired test (p = 0.05).

### Vegetation as a second opinion

`vegetation_status` compares the greenness (NDVI) of the site's district in the drought month with the same month from 2002 to 2023: `below` or `above` when it is at least half a standard deviation from the mean, otherwise `normal`. It comes from a different instrument than rainfall, so agreement makes a warning more credible and disagreement is a reason to check. It appears in the alert text and never changes a level. Five sites have no matching district in the source: Djibouti, Ali Sabieh, Garissa, Mandera, and Kisumu.

## Flood

A single regional rainfall threshold is misleading in the IGAD region. Lodwar and Kisumu do not share a climate. Flood watch therefore uses each site's own 1994–2023 distribution:

- latest daily rainfall, from the daily source
- latest 3-day rainfall, from the same source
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

Applying the rules to 1994–2023 gives these averages:

| Level | Flood, rain-only sites (22) | Flood, river sites (12) | Drought, all sites (34) |
| --- | --- | --- | --- |
| Moderate | 4.4% of days | 7.4% of days | 18.2% of months |
| High | 1.4% of days | 2.2% of days | 9.4% of months |
| Extreme | 0.2% of days | 0.2% of days | 5.2% of months |

River sites reach a flood level more often because they have three measures instead of two. These figures describe rarity in the same record that sets the limits. The next section compares the levels with real events.

## Validation

`scripts/validate_levels.py` applies the rules above to the whole archive and compares the levels with things that really happened. The results are in `data/processed/validation.json`, at `/validation`, and on the Methodology page.

Separation is the chance that an event scores higher than an ordinary period: 0.50 is a coin toss, 1.00 is perfect.

| Comparison | Events | Separation | High or worse: at events | High or worse: ordinary |
| --- | --- | --- | --- | --- |
| Drought and stressed vegetation, same month | 1,227 site-months | 0.77 (0.76–0.79) | 44% | 11% |
| Drought and declared emergencies, by country | 47 | 0.61 (0.54–0.68) | 49% | 31% |
| Flood and recorded floods, by site | 139 | 0.60 (0.56–0.64) | 44% | 32% |

What this means:

- **Drought levels carry real information.** A high level is four times as common when vegetation is stressed as when it is not. More than half of stressed months are still missed at that level, and other causes than rain also affect vegetation.
- **Drought levels say little about when an emergency is declared.** Declarations also depend on food prices, conflict, and policy, and often come later.
- **Flood levels are weak.** At least one moderate day falls in 60% of ordinary four-week periods in the flood season. The extreme level is reached about as often near recorded floods (6.5%) as in ordinary weeks (6.1%), so it is not evidence of a flood.

How the comparisons are made:

- *Stressed vegetation* is one standard deviation or more below the mean of that calendar month.
- *Emergencies*: the lowest country-average SPI-3 in the six months up to the declaration, against all months not close to one.
- *Floods*: the highest score from 7 days before the reported start to at most 21 days after it, against the same dates in years without a recorded flood within 60 days.

Reasons for caution: events are matched by place names in reports, reported dates are approximate, many floods were never recorded, and the 95% ranges treat events as independent, which makes them too narrow. A daily CHIRPS v2 series was also tried for the flood level. It scored 0.63 against 0.60, which is too small a gain on this evidence to justify a change.

The thresholds were not tuned on these events. Tuning and testing on the same events would make the result look better than it is.


## Combined status

The location status is the more severe of the drought and flood classes. Alerts are issued for moderate, high, and extreme drought or flood, stored once per site and snapshot date. If a correction changes the result for a stored date, the assessment and its alerts are replaced. The API lists only alerts from each site's latest assessment unless past alerts are requested.

## Alert text

`backend/app/alerts/composer.py` builds text from the numbers and an action template per hazard and level. Examples of data in the text: three-month rain, its normal value, SPI-3, and vegetation for drought; daily rain, 3-day rain, and river name plus discharge for flood. No language model is used.

The stored assessment `explanation` in `backend/app/services/assessment.py` is shorter: SPI-3 value with its month, flood score, and river name plus discharge and its date when used.

## Limits

This is a monitoring and watch system built from open reanalysis and a global hydrological model. It is not a substitute for national meteorological services, river gauges, or official warnings. GloFAS cells can miss small rivers, and ERA5 rainfall is a 25 km product. NASA POWER and ERA5 are mixed across sites for flood rain, so those comparisons carry a source difference. No forecast exists, and the thresholds have been tested but not tuned.
