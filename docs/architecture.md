# Architecture

The system has four layers.

1. **Vendored archive.** Daily precipitation, temperature, and reference evapotranspiration live in `data/raw/climate`. River discharge lives in `data/raw/discharge`. Country outlines live in `data/geo`. The site list and citations live in `data/catalog`.
2. **Analysis.** `scripts/analyze_climate.py` builds monthly totals, SPI series, local percentiles, per-site `analysis.json`, and `data/processed/snapshot.json`. It runs offline and reads only local files.
3. **API.** FastAPI reads the processed files, stores locations, assessments, and alerts in SQLite, and serves JSON. Startup does not call any external host.
4. **Dashboard.** React reads the API through a same-origin `/api` proxy and draws the map from the local GeoJSON.

## Backend modules

```text
backend/app/
  main.py                  FastAPI app, CORS, startup lifespan, routers
  config.py                Settings from environment or backend/.env
  data/store.py            Cached readers for catalog, sources, snapshot, analysis, GeoJSON
  db/session.py            Async SQLAlchemy engine and session
  models/                  Location, Assessment, Alert (SQLAlchemy)
  schemas/                 Pydantic response models for the three tables
  api/routes_overview.py   /, /health, /overview, /geo/countries, /sources
  api/routes_locations.py  /locations, /locations/{id}, /locations/{id}/analysis
  api/routes_alerts.py     /alerts, /locations/{id}/alerts
  alerts/composer.py       Local alert text and action templates
  services/assessment.py   Seed locations, persist assessments and alerts, explain()
```

## Startup flow

1. `Base.metadata.create_all` creates the tables if they do not exist.
2. `seed_locations` inserts catalog sites that are missing.
3. `persist_assessments` reads `snapshot.json` and each site's `analysis.json`. For each site, it skips work when an identical assessment for the same `(location_id, as_of)` already exists. If the stored result differs, the assessment and its alerts for that date are replaced. Otherwise it stores an assessment and, for moderate, high, or extreme drought or flood levels, an alert.
4. Because of step 3, a rebuilt snapshot with a new date or a corrected result is picked up on the next restart. A restart with unchanged data adds no rows.

The database file is `data/igad.db` and is gitignored. Alembic migrations exist for deployments that prefer migrations over `create_all`; keep the migration in sync with the models when either changes.

Alert text is composed in process from templates. The previous Gemini and Open-Meteo runtime clients were removed because they made the warning depend on keys and network access.

## Frontend structure

```text
frontend/src/
  App.jsx                  Header, navigation, routes
  api/client.js            fetch wrapper for /api and endpoint helpers
  pages/OverviewPage.jsx   Risk counts, regional map, site list, country filter
  pages/LocationPage.jsx   Site stats, rain/discharge chart, SPI chart, local alerts
  pages/AlertsPage.jsx     Regional alert list
  pages/MethodologyPage.jsx Method text and source citations
  components/RegionMap.jsx SVG map over local GeoJSON with clickable markers
  components/RiskTrendChart.jsx Recharts line chart
  components/RiskBadge.jsx Risk colour badge
  components/AlertCard.jsx One alert row
```

Routes: `/`, `/locations/:locationId`, `/alerts`, `/methodology`. No state library and no authentication. The dev server proxies `/api` to `http://127.0.0.1:8000` in `vite.config.js`.

## What was removed in the offline pivot

PostgreSQL, Docker Compose, live Open-Meteo clients, the Gemini alert client, the generic data-source and risk-engine registries, and the hazard reading and risk threshold tables no longer exist. Old Alembic migration 001 was rewritten to match the current tables; older databases from the prototype need a fresh start.

## Known architecture limits

- `GET /overview` runs one assessment query per site (34 queries). Fine at this size, not efficient at scale.
- `load_analysis`, `load_snapshot`, and similar readers are cached in memory with `lru_cache`. After rebuilding the archive, restart the API to see new data.
- Alert limit defaults to 50 and returns no total count.
- See [status.md](status.md) for the full list of outdated or incomplete items.
