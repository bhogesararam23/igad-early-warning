# Architecture

The system has four layers, joined by files. Only the maintainer scripts use the network.

```mermaid
flowchart TB
    subgraph M[Refresh tools, run daily on GitHub]
        DL[Download scripts] --> RAW[(data/raw)]
        RAW --> AN[analyze_climate.py]
        CAT[(data/catalog)] --> AN
        AN --> PROC[(data/processed)]
        EV[(data/validation)] --> VAL[validate_levels.py]
        RAW --> VAL --> PROC
    end
    subgraph R[Running system, offline]
        PROC --> API[FastAPI]
        CAT --> API
        GEO[(data/geo)] --> API
        API <--> DB[(SQLite)]
        API -->|JSON| UI[React dashboard]
    end
    NET[Open data services] --> DL
```

1. **Vendored archive.** Daily precipitation, temperature, and reference evapotranspiration live in `data/raw/climate`. River discharge lives in `data/raw/discharge`. Monthly rainfall, vegetation, the second rain source, and the rain forecast are four tables in `data/raw`. Recorded events live in `data/validation`. Country outlines live in `data/geo`. The site list and citations live in `data/catalog`.
2. **Analysis.** `scripts/analyze_climate.py` builds SPI series, a vegetation check, a second rain check, the flood outlook, local percentiles, per-site `analysis.json`, and `data/processed/snapshot.json`. `scripts/validate_levels.py` checks past levels against recorded events. Both run offline.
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
  api/routes_overview.py   /, /health, /overview, /geo/countries, /sources,
                           /validation
  api/routes_locations.py  /locations, /locations/{id}, /locations/{id}/analysis
  api/routes_alerts.py     /alerts, /locations/{id}/alerts
  alerts/composer.py       Local alert text and action templates
  services/assessment.py   Seed locations, persist assessments and alerts, explain()
```

## Startup flow

1. `Base.metadata.create_all` creates the tables if they do not exist.
2. `seed_locations` inserts catalog sites that are missing.
3. `persist_assessments` reads `snapshot.json` and each site's `analysis.json`. For each site, it skips work when an identical assessment for the same `(location_id, as_of)` already exists. If the stored result differs, the assessment and its alerts for that date are replaced. Stored results newer than the snapshot are removed, because a corrected archive can end earlier. Otherwise it stores an assessment and, for moderate, high, or extreme drought or flood levels, an alert.
4. Because of step 3, a rebuilt snapshot with a new date or a corrected result is picked up on the next restart. A restart with unchanged data adds no rows.

```mermaid
flowchart LR
    S[Result for one site and date] --> Q{Already stored?}
    Q -->|no| ADD[Store it and its alerts]
    Q -->|yes, identical| SKIP[Do nothing]
    Q -->|yes, but different| REP[Replace it and its alerts]
```

The database file is `data/igad.db` and is gitignored. Alembic migrations exist for deployments that prefer migrations over `create_all`; keep the migration in sync with the models when either changes.

Alert text is composed in process from templates. The previous Gemini and Open-Meteo runtime clients were removed because they made the warning depend on keys and network access.

## Frontend structure

```text
frontend/src/
  App.jsx                  Header, navigation, routes
  api/client.js            fetch wrapper for /api and endpoint helpers
  pages/OverviewPage.jsx   Risk counts, regional map, site list, country filter
  pages/LocationPage.jsx   Site stats, rain, river, and SPI charts, local alerts
  pages/AlertsPage.jsx     Regional alert list, sorted and filterable
  pages/MethodologyPage.jsx Method text, validation, source citations
  components/RegionMap.jsx SVG map over local GeoJSON with clickable markers
  components/RiskTrendChart.jsx Recharts line chart
  components/RiskBadge.jsx Risk colour badge
  components/AlertCard.jsx One alert row
  components/Select.jsx    Labelled filter menu
  components/ValidationTable.jsx One validation result
  lib/risk.js              Sorting, filtering, counting, data age
```

Routes: `/`, `/locations/:locationId`, `/alerts`, `/methodology`. No state library and no authentication. The dev server proxies `/api` to `http://127.0.0.1:8000` in `vite.config.js`.

## What was removed in the offline pivot

PostgreSQL, Docker Compose, live Open-Meteo clients, the Gemini alert client, the generic data-source and risk-engine registries, and the hazard reading and risk threshold tables no longer exist. Old Alembic migration 001 was rewritten to match the current tables; older databases from the prototype need a fresh start.

## Known limits

See [Status and known gaps](status.md). For a file-by-file tour, see the [Code guide](code-guide.md).
