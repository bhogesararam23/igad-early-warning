# Data

## Runtime rule

After the archive is in the repository, the API and dashboard read local files only. Download scripts are maintainer tools.

## Catalogs

- `data/catalog/locations.json` — 34 sites with id, name, country, region, latitude, longitude, and livelihood. `vegetation_area` names the district used for vegetation. Thirteen sites also have `river_name` plus `river_latitude` and `river_longitude` snapped onto a nearby GloFAS channel. Sites without those fields have no river series. The coordinates are GloFAS cell centres. On 2026-12-24 the points for Gode, Semera, Gambela, Mandera, and Kismayo were moved by up to two cells onto the real channel; the earlier points carried almost no water.
- `data/catalog/sources.json` — runtime policy, climatology period (1994-01-01 to 2023-12-31), observation period (1994-01-01 to 2026-12-20), and source citations with licences.

## Climate

Files: `data/raw/climate/<location-id>.csv.gz` (34 files).

Columns: `date`, `precipitation_sum`, `rain_sum`, `precipitation_hours`, `temperature_2m_max`, `temperature_2m_min`, `et0_fao_evapotranspiration`.

Sources:

- The first seven archived sites (Djibouti, Eritrea, and part of Ethiopia) came from the Open-Meteo Historical Weather API (ERA5 family). These files have values for all six columns.
- The other 27 sites came from NASA POWER daily agroclimatology after the Open-Meteo archive rate limit was reached. These files have empty `precipitation_hours` and empty `et0_fao_evapotranspiration`.

Both products are open. The period starts in 1994, and all files run to 2026-12-20, so the 1994–2023 climatology has thirty years before the recent window.

These daily files drive the flood level and the dry-day count. Drought uses the monthly table below.

## Monthly rainfall

File: `data/raw/chirps_monthly.csv`, one row per month from January 1993 and one column per site, in mm.

Source: CHIRPS v3.0 from the Climate Hazards Center, which combines satellite estimates with rain gauges on a 0.05° grid. Each value is the mean of the 5 × 5 land cells around the site. The newest months are preliminary and are replaced on the next refresh.

## Second rain source

File: `data/raw/area_rain_daily.csv.gz`, one row per day from January 1994 and one column per site, in mm.

Source: NOAA ARC2, a daily 0.1° satellite and gauge estimate for Africa. Each value is the mean of all cells within 100 km of the site. A day runs from 06:00 to 06:00 UTC. Empty rows are days that NOAA did not publish or whose file is damaged. New days appear about a day later. It confirms flood warnings and adds wet ground to the flood outlook. It never sets a level.

## Rain forecast

File: `data/raw/rain_forecast.csv.gz`, one row per forecast run and one column per site: rain expected in the next five days, in mm.

Source: NOAA GEFS version 12, 0.25°, 00:00 UTC run, mean of five members and of all cells within 50 km. Runs from days 1, 6, 11, 16, 21, and 26 of each month since 2001 are kept as the record. The newest run is added for the outlook, and is replaced at the next refresh unless it falls on one of those days. There are no runs from January to 23 September 2020, between the two NOAA archives.

## Vegetation

File: `data/raw/vegetation_monthly.csv`, monthly mean NDVI from July 2002 for 29 sites.

Source: WFP subnational vegetation data from NASA MODIS, published on the Humanitarian Data Exchange. The district for each site is `vegetation_area` in the catalog, found by placing the site in the official boundaries. It is a district, or a region where the source has no district. Five sites have no match.

## Recorded events

Files: `data/validation/recorded_floods.csv` and `data/validation/recorded_droughts.csv`. They are used only to check the levels.

Floods come from the Dartmouth Flood Observatory (to 2019), GLIDE, and Groundsource, a dataset of floods found in news reports since 2000. An official flood is kept when its description names a monitored place. A news flood is kept when at least two records lie within 25 km of a site, each no more than 7 days after the one before. Reports within 21 days of each other are merged. Droughts are GLIDE drought notices per country, with notices within 270 days counted as one emergency.

## River discharge

Files: `data/raw/discharge/<location-id>.csv.gz` (13 files).

Columns: `date`, `river_discharge` (m³/s).

Source: Open-Meteo Flood API, GloFAS v4. Discharge is stored only for sites where a nearby channel returns a meaningful series. Settlement coordinates are not always on the model river, so the catalog stores a river coordinate chosen near the channel. Series start in 1997 and end 2026-12-20. Values from 2026-12-10 on come from a different upstream model run and are ignored by the analysis (see [methodology.md](methodology.md)).

## Boundaries

`data/geo/igad_countries.geojson` is a filtered extract of Natural Earth 1:110m Admin 0 countries, public domain. It holds IGAD members plus neighbours for context. Natural Earth's "S. Sudan" is renamed to "South Sudan", and the filter stops if any expected country is missing. `Somaliland` is marked `igad_member: true` in the filter script, while the catalog files Hargeisa under Somalia.

## Raw manifest

`data/raw/manifest.json` records, per site, where the climate series came from and whether a discharge series exists, with record counts and dates. It is written by `scripts/download_open_data.py`.

## Processed outputs

`scripts/analyze_climate.py` writes:

- `data/processed/<location-id>/analysis.json` — keys: `location_id`, `climatology`, `latest`, `monthly` (all months from 1994, from the daily source), `spi` (all complete months from 1994, from CHIRPS), `daily_recent` (last 365 days)
- `data/processed/validation.json` — written by `scripts/validate_levels.py`
- `data/processed/snapshot.json` — `generated_on`, `method`, `river_source_break`, and one card per site (catalog fields plus `latest`)

The snapshot `generated_on` is the day the script ran (2026-12-25 for the current archive). Site `as_of` is the last climate day available (2026-12-20).

Current snapshot counts: 19 low, 11 moderate, 3 high, 1 extreme.

## Automatic refresh

The workflow `.github/workflows/refresh.yml` runs every day at 13:43 UTC. It downloads new data, rebuilds the results, runs the tests, and publishes `data/raw` and `data/processed` on the branch `data-latest`. `main` keeps the snapshot described in these pages.

To use the newest data, run this in your clone and restart the API:

```bash
git fetch origin data-latest
git checkout FETCH_HEAD -- data/raw data/processed
```

To go back to the data of your branch, run `git restore --staged --worktree data`.

How it behaves:

- **One commit only.** `data-latest` is replaced every day, because keeping every version would add almost 2 GB a year. Do not build work on that branch.
- **Each run continues from the last one**, unless the archive or the site list on `main` has changed since. Then it starts from `main`.
- **A failed source does not stop the others.** A download is stopped after ten minutes. A failed source keeps its old data, the rest is published, and the run is marked as failed so that someone looks at it. Sites can then end on different dates.
- **Nothing is published** when the results cannot be rebuilt or a test fails.
- CHIRPS and vegetation are updated on Mondays. Start the workflow by hand with *Also update the monthly sources* to do it sooner.
- **To start over**, for example after a provider sent bad values, delete the branch `data-latest`. The next run starts from `main`.
- `validation.json` is not recalculated. A maintainer does that when a method or the event records change.

GitHub pauses scheduled workflows in a public repository after 60 days without activity. They can be switched on again under *Actions*.

## Rebuild steps

To do everything at once, run `scripts/refresh.py --all` with the requirements below. The single steps are:

```bash
.venv/bin/pip install -r scripts/requirements.txt    # once

.venv/bin/python scripts/download_open_data.py       # daily climate and rivers
.venv/bin/python scripts/download_monthly_data.py    # CHIRPS rainfall and vegetation
.venv/bin/python scripts/download_area_rain.py       # second rain source
.venv/bin/python scripts/download_rain_forecast.py   # flood outlook, after the line above
.venv/bin/python scripts/analyze_climate.py          # local only
.venv/bin/python scripts/validate_levels.py          # local only
```

The download scripts add new dates to the existing files and replace recent provisional values: the last 120 days, the last three months of CHIRPS, or the last 14 days of ARC2. A normal forecast refresh takes a minute or two; building that table from nothing takes several hours. If one provider fails, the daily script keeps that site's old file, continues, lists what is missing, and exits with an error. Run it again before publishing, or sites will end on different dates.

Open-Meteo has a daily request limit per network address. On a shared address it can already be used up; try again the next day.

Run `scripts/download_event_records.py` only to rebuild the event lists. They change rarely. It downloads 440 MB; use `--groundsource` to give it a copy you already have.

Then restart the API. The startup refresh adds assessments with a new `as_of` date and replaces stored ones whose result has changed.

## Known gaps

To rebuild the boundaries, first download Natural Earth 1:110m Admin 0 countries to `data/geo/ne_110m_admin_0_countries.geojson`. See [Status and known gaps](status.md) for the full list.

## Citation

Funk, C. et al. (2026). The Climate Hazards Center Infrared Precipitation with Stations, Version 3. Scientific Data 13, 718. https://doi.org/10.1038/s41597-026-07096-4

World Food Programme. Subnational NDVI, from NASA MODIS, through the Humanitarian Data Exchange (CC BY).

Brakenridge, G. R. Global Active Archive of Large Flood Events. Dartmouth Flood Observatory (CC BY).

Mayo, R. et al. (2026). Groundsource: A Dataset of Flood Events from News. Zenodo (CC BY 4.0). https://doi.org/10.5281/zenodo.24553440

Novella, N. S. and Thiaw, W. M. (2013). African Rainfall Climatology Version 2 for Famine Early Warning Systems. Journal of Applied Meteorology and Climatology 52, 588–606.

GLIDE disaster events, through the Humanitarian Data Exchange (CC BY-IGO).

Zippenfenig, P. (2023). Open-Meteo.com Weather API. Zenodo. https://doi.org/10.5281/ZENODO.7970649

Hersbach, H. et al. (2023). ERA5 hourly data on single levels from 1940 to present. Copernicus Climate Change Service.

GloFAS river discharge, Copernicus Emergency Management Service.

NASA Langley Research Center POWER Project. Prediction Of Worldwide Energy Resources.

Natural Earth. Free vector and raster map data @ naturalearthdata.com.
