# Status and outdated items

This file lists what is incomplete, stale, or inconsistent in the repository as of 2026-12-23. Update it when an item is fixed.

## Code that is outdated or incomplete

### Scripts

| Item | Problem | Effect |
| --- | --- | --- |
| `scripts/download_open_data.py` | The manifest and docs mention ERA5, but the script only calls NASA POWER. | A rebuild cannot reproduce the seven ERA5 climate files. |
| `scripts/download_open_data.py` | Existing climate files are cached and never replaced. | Rerunning the script does not bring new dates into the archive. |
| `scripts/download_open_data.py` | `END_DATE` and `DISCHARGE_END` are fixed strings (2026-12-15). | A refresh needs a manual edit first. |
| `scripts/download_open_data.py` | `PAUSE_SECONDS`, retry counts, and NASA POWER missing-value cleanup are simple. | Rate limits or new missing-value codes can still fail a run. |
| `scripts/filter_igad_geojson.py` | Reads `data/geo/ne_110m_admin_0_countries.geojson`, which is gitignored and absent. | The script cannot run without a manual download. |
| `scripts/analyze_climate.py` | `consecutive_dry_days` computes `streak` and `best`, but returns the current streak. | The name and field meaning are the current dry streak, not the longest streak. |
| `scripts/analyze_climate.py` | Mixed ERA5 and NASA POWER input; NASA rows have no ET0. | `et0_mm` is null and `water_balance_mm` equals precipitation for 27 sites. |
| `scripts/analyze_climate.py` | Uses only p99 for the flood score; p90 and p95 are stored but unused. | Method text mentions percentiles but scoring uses one threshold. |

### Backend

| Item | Problem | Effect |
| --- | --- | --- |
| `backend/app/api/routes_overview.py` | One assessment query per site. | 34 queries per `/overview` call. Fine now, slow at scale. |
| `backend/app/api/routes_alerts.py` | Default limit 50, no total count. | Callers cannot tell when more alerts exist. |
| `backend/app/api/routes_locations.py` | Analysis route has no response model. | Response shape is not validated or documented by the API schema. |
| `backend/app/services/assessment.py` | `explain()` always starts with "Drought is classified from SPI-3", even when SPI-3 is missing. | Explanation can show `None`. |
| `backend/app/models` and `alembic` | Startup creates tables with `create_all`; migration 001 now matches the models but nothing enforces that. | A model change must update the migration by hand. |
| `backend/app/config.py` | `DATA_DIR` cannot be set by environment. | Tests and alternate archives must use the repository `data/` folder. |
| `backend/tests` | No tests for flood scoring, analysis script output, or snapshot refresh with a new date. | Regressions in those areas are not caught. |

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
| `data/raw/manifest.json` | Says `existing-archive` for the first seven sites, not which source. | Source per cached site must be inferred from columns. |
| `backend/alembic/README` | Generic Alembic text only. | No project-specific migration steps. |

## Past documentation that is now wrong

Older revisions of the README described a live PostgreSQL + Gemini prototype with Docker Compose, live Open-Meteo data sources, `GEMINI_API_KEY`, and a `hazards` API. Those parts were removed in the offline pivot. Do not follow old commit documentation for setup. The current setup needs only Python, Node, and the files in this repository.

## Fixed in the latest work

- `backend/requirements.txt` now asks for `sqlalchemy[asyncio]`, which installs `greenlet`. Before this, a fresh install failed to start the async API.
- Alembic `env.py` no longer imports deleted models; migration 001 matches the current tables.
- Startup now stores assessments and alerts for snapshot dates not yet present, instead of only when the table was empty.
- A restart test checks that no duplicate assessments or alerts are added.
- Map markers on the overview now open the location page.
