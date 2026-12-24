# Status and outdated items

This file lists what is incomplete, stale, or inconsistent in the repository as of 2026-12-24. Update it when an item is fixed.

## Code that is outdated or incomplete

### Scripts

| Item | Problem | Effect |
| --- | --- | --- |
| `scripts/download_open_data.py` | The manifest and docs mention ERA5, but the script only calls NASA POWER. | A rebuild cannot reproduce the seven ERA5 climate files. |
| `scripts/download_open_data.py` | Existing climate files are cached and never replaced. | Rerunning the script does not bring new dates into the archive. |
| `scripts/download_open_data.py` | `END_DATE` and `DISCHARGE_END` are fixed strings (2026-12-15). | A refresh needs a manual edit first. |
| `scripts/download_open_data.py` | `PAUSE_SECONDS`, retry counts, and NASA POWER missing-value cleanup are simple. | Rate limits or new missing-value codes can still fail a run. |
| `scripts/filter_igad_geojson.py` | Reads `data/geo/ne_110m_admin_0_countries.geojson`, which is gitignored and absent. | The script cannot run without a manual download. |
| `scripts/analyze_climate.py` | Mixed ERA5 and NASA POWER input; NASA rows have no ET0. | `et0_mm` is null and `water_balance_mm` equals precipitation for 27 sites. |
| `data/raw/discharge` | The upstream model run changed on 2026-12-10 and the newer values do not match the record. | The last usable river value is 2026-12-09. If upstream does not recover, river scoring stops 10 days later and flood watch uses rain only. |
| `data/raw/discharge/ss-wau.csv.gz` | Modelled Jur flow fades from about 49 m³/s (1997) to 0 (2025). | Wau has no river-based flood watch. |
| `scripts/analyze_climate.py` | Flood classes are ranks, not calibrated against recorded floods. | A class says how unusual a value is, not how much damage to expect. |

### Backend

| Item | Problem | Effect |
| --- | --- | --- |
| `backend/app/api/routes_overview.py` | One assessment query per site. | 34 queries per `/overview` call. Fine now, slow at scale. |
| `backend/app/api/routes_alerts.py` | Default limit 50, no total count. | Callers cannot tell when more alerts exist. |
| `backend/app/api/routes_locations.py` | Analysis route has no response model. | Response shape is not validated or documented by the API schema. |
| `backend/app/models` and `alembic` | Startup creates tables with `create_all`; migration 001 now matches the models but nothing enforces that. | A model change must update the migration by hand. |

### Frontend

| Item | Problem | Effect |
| --- | --- | --- |
| `frontend/src/pages/LocationPage.jsx` | The API returns `monthly` and `climatology`, but the page does not show them. | Climatology detail exists but is unused in the UI. |
| `frontend/src/components/RegionMap.jsx` | Map bounds are fixed constants. | Adding sites outside the IGAD box would draw them off the map. |
| `frontend/src/components/RiskTrendChart.jsx` | Recharts pushes the minified bundle over 500 kB. | Build warns about chunk size. |
| `frontend` | No tests and no lint script. | UI changes are only checked by build. |
| `frontend/src/pages/AlertsPage.jsx` | Fetches only the default 50 alerts and has no filter. | Older or filtered alerts are not reachable from the UI. |
| `frontend` | No login, mobile-specific layout, or accessibility review. | Only a desktop operator can work with it comfortably. |

### Configuration and leftovers

| Item | Problem | Effect |
| --- | --- | --- |
| `backend/.env.sample` | Relative SQLite URL `../data/igad.db`. | Works only when the API starts from `backend/`. |
| `backend/requirements.txt` | Includes `pyyaml`, `alembic`, `numpy`, `pytest-asyncio`, and `httpx`. | Current app code uses only some of these directly; Alembic is optional. |
| `backend/alembic/README` | Generic Alembic text only. | No project-specific migration steps. |

## Past documentation that is now wrong

Older revisions of the README described a live PostgreSQL + Gemini prototype with Docker Compose, live Open-Meteo data sources, `GEMINI_API_KEY`, and a `hazards` API. Those parts were removed in the offline pivot. Do not follow old commit documentation for setup. The current setup needs only Python, Node, and the files in this repository.

## Fixed in the latest work

- An unfinished month is compared with the same days in earlier years. Before, mid-month snapshots overstated drought; Massawa and Kisumu were each one class too high.
- Flood scoring uses true percentile ranks instead of a ratio to the 99th percentile, which reported a flood watch at Malakal and Juba on almost half of all days.
- River points for Gode, Semera, Gambela, Mandera, and Kismayo now sit on the real channel.
- River values are ignored after an upstream model change, when stale, and when the record drifts; `river_status` states the reason.
- Corrected results replace stored ones on restart, and alerts from earlier snapshots are hidden by default.
- South Sudan is back on the map.
- The download script keeps manifest entries of cached files, and the manifest names ERA5 for the first seven sites.
- `explain()` no longer prints `None`.
- `DATA_DIR` was listed here as not configurable; it can be set by environment variable.
- CI runs the backend tests and the frontend build.
- `backend/requirements.txt` now asks for `sqlalchemy[asyncio]`, which installs `greenlet`. Before this, a fresh install failed to start the async API.
- Alembic `env.py` no longer imports deleted models; migration 001 matches the current tables.
- Startup now stores assessments and alerts for snapshot dates not yet present, instead of only when the table was empty.
- A restart test checks that no duplicate assessments or alerts are added.
- Map markers on the overview now open the location page.
