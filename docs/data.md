# Data

## Runtime rule

After the archive is in the repository, the API and dashboard read local files only. Download scripts are maintainer tools.

## Catalogs

- `data/catalog/locations.json` — 34 sites with id, name, country, region, latitude, longitude, and livelihood. Thirteen sites also have `river_name` plus `river_latitude` and `river_longitude` snapped onto a nearby GloFAS channel. Sites without those fields have no river series. The coordinates are GloFAS cell centres. On 2026-12-24 the points for Gode, Semera, Gambela, Mandera, and Kismayo were moved by up to two cells onto the real channel; the earlier points carried almost no water.
- `data/catalog/sources.json` — runtime policy, climatology period (1994-01-01 to 2023-12-31), observation period (1994-01-01 to 2026-12-15), and source citations with licences.

## Climate

Files: `data/raw/climate/<location-id>.csv.gz` (34 files).

Columns: `date`, `precipitation_sum`, `rain_sum`, `precipitation_hours`, `temperature_2m_max`, `temperature_2m_min`, `et0_fao_evapotranspiration`.

Sources:

- The first seven archived sites (Djibouti, Eritrea, and part of Ethiopia) came from the Open-Meteo Historical Weather API (ERA5 family). These files have values for all six columns.
- The other 27 sites came from NASA POWER daily agroclimatology after the Open-Meteo archive rate limit was reached. These files have empty `precipitation_hours` and empty `et0_fao_evapotranspiration`.

Both products are open. The period starts in 1994, and all files run to 2026-12-15, so the 1994–2023 climatology has thirty years before the recent window.

## River discharge

Files: `data/raw/discharge/<location-id>.csv.gz` (13 files).

Columns: `date`, `river_discharge` (m³/s).

Source: Open-Meteo Flood API, GloFAS v4. Discharge is stored only for sites where a nearby channel returns a meaningful series. Settlement coordinates are not always on the model river, so the catalog stores a river coordinate chosen near the channel. Series start in 1997 and end 2026-12-15. Values from 2026-12-10 on come from a different upstream model run and are ignored by the analysis (see [methodology.md](methodology.md)).

## Boundaries

`data/geo/igad_countries.geojson` is a filtered extract of Natural Earth 1:110m Admin 0 countries, public domain. It holds IGAD members plus neighbours for context. Natural Earth's "S. Sudan" is renamed to "South Sudan", and the filter stops if any expected country is missing. `Somaliland` is marked `igad_member: true` in the filter script, while the catalog files Hargeisa under Somalia.

## Raw manifest

`data/raw/manifest.json` records, per site, where the climate series came from and whether a discharge series exists, with record counts and dates. Entries for cached files are kept when the script runs again. It is written by `scripts/download_open_data.py`.

## Processed outputs

`scripts/analyze_climate.py` writes:

- `data/processed/<location-id>/analysis.json` — keys: `location_id`, `climatology`, `latest`, `monthly` (all months from 1994), `spi` (same length), `daily_recent` (last 365 days)
- `data/processed/snapshot.json` — `generated_on`, `method`, `river_source_break`, and one card per site (catalog fields plus `latest`)

The snapshot `generated_on` is the day the script ran (2026-12-24 for the current archive). Site `as_of` is the last climate day available (2026-12-15).

Current snapshot counts: 24 low, 6 moderate, 3 high, 1 extreme.

## Rebuild steps

```bash
python scripts/download_open_data.py   # contacts NASA POWER and Open-Meteo Flood API
python scripts/analyze_climate.py      # local only
```

Then restart the API. The startup refresh adds assessments with a new `as_of` date and replaces stored ones whose result has changed.

## Known outdated or incomplete data code

These points are also listed in [status.md](status.md).

1. **`download_open_data.py` never downloads ERA5.** Its manifest text says "open-meteo-era5 where already archived, otherwise nasa-power", and its code only calls NASA POWER. Existing files are reused when present and larger than 1000 bytes, so running the script again does not refresh the archive.
2. **Fixed end dates.** `END_DATE = "20261215"` and `DISCHARGE_END = "2026-12-15"` are hardcoded. Update them or make them relative before a refresh.
3. **Mixed columns.** Because NASA POWER has no `et0_fao_evapotranspiration`, `et0_mm` is null and `water_balance_mm` equals precipitation for 27 sites.
4. **Boundary filter source is missing.** `scripts/filter_igad_geojson.py` reads `data/geo/ne_110m_admin_0_countries.geojson`, which is gitignored and not in the repository. Download Natural Earth 1:110m Admin 0 first to rerun it.
5. **River checks.** A GloFAS cell is ignored when its 99th percentile is below 10 m³/s, which can also drop small rivers. Wau is ignored because its modelled flow fades out over the record.
6. **`backend/.env.sample`** uses `DATABASE_URL=sqlite+aiosqlite:///../data/igad.db`. SQLite resolves this relative to the working directory, so it only works when the API starts from `backend/`.

## Citation

Zippenfenig, P. (2023). Open-Meteo.com Weather API. Zenodo. https://doi.org/10.5281/ZENODO.7970649

Hersbach, H. et al. (2023). ERA5 hourly data on single levels from 1940 to present. Copernicus Climate Change Service.

GloFAS river discharge, Copernicus Emergency Management Service.

NASA Langley Research Center POWER Project. Prediction Of Worldwide Energy Resources.

Natural Earth. Free vector and raster map data @ naturalearthdata.com.
