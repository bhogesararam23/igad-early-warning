# Code guide

A tour of the source for someone about to change it. For the bigger picture, start with [Architecture](architecture.md).

## The short version

The project is three small programs joined by files:

1. **Scripts** turn raw daily data into results. All the science is here.
2. **Backend** stores those results and serves them as JSON. It never recalculates a risk level.
3. **Frontend** displays the JSON. It never decides a risk level either.

So if a risk level looks wrong, look in `scripts/analyze_climate.py`. If the level is right but the wording or display is wrong, look in the backend or frontend.

## Scripts

### `analyze_climate.py`

The core of the project. For each site it reads the raw files and writes `analysis.json`, then writes one `snapshot.json` for the region. All thresholds are named constants at the top of the file.

| Step | Functions |
| --- | --- |
| Read and clean | `read_csv_gz`, `to_float`, `drop_unreported_days` |
| Monthly rain | `monthly_totals`, `rolling_sum` |
| Drought index | `gamma_parameters` fits normal rainfall, `spi_from_params` scores a total against it |
| Unfinished months | `month_to_date_climatology` cuts past years at the same day of the month |
| Flood score | `percentile_rank`, `rain_rank` |
| River checks | `find_source_break` looks across all rivers, `river_status` judges one |
| Levels | `drought_class`, `flood_class` |
| Assembly | `analyze_location` for one site, `main` for all |

`find_source_break` runs before any site is analysed because it needs every river at once. The others work on one site at a time.

### `download_open_data.py`

Fetches climate from NASA POWER and river flow from the Open-Meteo Flood API, with retries and pauses for rate limits. It skips files that already exist and records where each file came from in `data/raw/manifest.json`.

### `filter_igad_geojson.py`

Cuts the world boundary file down to IGAD and its neighbours. It stops with an error if an expected country is missing.

## Backend

FastAPI with async SQLAlchemy, in `backend/app`.

| Path | Role |
| --- | --- |
| `main.py` | Creates the app. On startup it creates tables, adds sites, and stores results. |
| `config.py` | Settings, see below |
| `data/store.py` | Reads the JSON files once and keeps them in memory |
| `services/assessment.py` | Decides what to store. Compares each result with the database, then adds, replaces, or skips it. |
| `alerts/composer.py` | Alert wording and suggested actions |
| `api/` | One file per group of endpoints |
| `models/`, `schemas/` | Database tables and response shapes |

### Settings

Set these as environment variables or in `backend/.env`.

| Name | Default | Use |
| --- | --- | --- |
| `DATABASE_URL` | SQLite at `data/igad.db` | Database location |
| `DATA_DIR` | `data/` in the repository | Use a different archive |
| `CORS_ORIGINS` | Local ports 5173 and 4173 | Browser origins allowed to call the API directly |
| `ENVIRONMENT` | `dev` | Reserved, not used yet |

### Database changes

The app creates missing tables on startup but does not alter existing ones. When a model changes, add an Alembic migration too. See `backend/alembic/README`.

## Frontend

React with Vite and Tailwind CSS, in `frontend/src`.

| Path | Role |
| --- | --- |
| `App.jsx` | Header and routes |
| `api/client.js` | Every call to the API |
| `pages/` | One file per screen. Each loads its own data. |
| `components/RegionMap.jsx` | Draws the map as plain SVG, with no map library or tiles |
| `components/RiskTrendChart.jsx` | Line chart, built on Recharts |
| `components/RiskBadge.jsx` | Level label and its colours |
| `components/AlertCard.jsx` | One alert |

In development, Vite forwards `/api` to port 8000. The colours for each level are defined in both `RiskBadge.jsx` and `RegionMap.jsx`, so change them together.

## Tests

| File in `backend/tests` | Covers |
| --- | --- |
| `test_spi.py` | Drought index and level boundaries |
| `test_analysis.py` | Unfinished months, flood scoring, river checks, map countries |
| `test_refresh.py` | Corrected results, hidden past alerts, explanation text |
| `test_api.py` | Endpoints and restart without duplicates |
| `test_alerts.py` | Alert wording |
| `test_download.py` | Source records when a download fails half way |

The tests use a temporary database, `data/test_igad.db`, and never touch yours.

## Common changes

**Change a threshold.** Edit the constant in `analyze_climate.py`, except the drought limits, which are inside `drought_class`. Update the tests, `docs/methodology.md`, and the dashboard's Methodology page. Run the analysis script and restart the API.

**Add a site.** Add it to `data/catalog/locations.json`, run the download script, run the analysis script, then restart the API. For a site with a river, set `river_latitude` and `river_longitude` to the centre of a GloFAS cell on the channel, and confirm that `river_status` is `used`. `test_api.py` checks for exactly 34 sites, so update it too.

**Change alert wording.** Edit `alerts/composer.py`. Alerts already in the database keep their old wording until their result changes or the database is deleted.

**Add an endpoint.** Add a route in `backend/app/api`, a helper in `frontend/src/api/client.js`, a test, and an entry in `docs/api.md`.
