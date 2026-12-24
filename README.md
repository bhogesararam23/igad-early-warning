# IGAD Early Warning

Open-source drought and flood early warning for the IGAD region: Djibouti, Eritrea, Ethiopia, Kenya, Somalia, South Sudan, Sudan, and Uganda.

The running system is offline. It reads climate, river-discharge, and boundary files stored in this repository. No API key, hosted model, or live weather service is required to start the dashboard.

## What it does

- Monitors 34 settlements across all eight IGAD member states
- Classifies drought with SPI-1 and SPI-3 against a 1994–2023 climatology
- Classifies flood watch from local rainfall percentiles and, where a reliable river series is available (12 of 13 river sites), GloFAS discharge percentiles
- Writes plain-language alerts from the assessment itself
- Shows a regional map, location time series, an alerts list, and the open-data methodology

The risk class comes from the vendored observations and the published method. Alert text only explains that result.

## Quick start

Python 3.12+ and Node.js 20+ are enough. PostgreSQL and Docker are no longer required.

```bash
# from the repository root
python -m venv .venv
.venv/bin/pip install -r backend/requirements.txt   # Windows: .venv\Scripts\pip
cd frontend && npm install && cd ..

# API (port 8000)
cd backend
../.venv/bin/python -m uvicorn app.main:app --reload --port 8000

# UI, in a second terminal (port 5173)
cd frontend
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies `/api` to the local FastAPI process.

On the first start, the API creates `data/igad.db`, seeds the 34 locations, and stores one assessment per site plus alerts for moderate, high, and extreme levels. On later starts it adds new snapshot dates and replaces stored results that a method or data correction has changed.

## Repository layout

```text
ROADMAP.md           Past, present, and future of the project
docs/                Architecture, API, data, methodology, status
data/catalog/        Location list and source citations
data/raw/            Vendored daily climate and river-discharge archives plus manifest
data/processed/      Climatology, SPI series, per-site analysis, and the current snapshot
data/geo/            Offline IGAD country boundaries
scripts/             Download, boundary filter, and analysis
backend/             FastAPI service over the local archive
frontend/            React dashboard
```

## API at a glance

| Method | Path | Use |
| --- | --- | --- |
| GET | `/` | Service name and docs link |
| GET | `/health` | Service status, site count, snapshot date |
| GET | `/overview` | Risk counts and site cards |
| GET | `/locations` | All 34 locations |
| GET | `/locations/{id}` | One location |
| GET | `/locations/{id}/analysis` | Full local analysis for one site |
| GET | `/locations/{id}/alerts` | Alerts for one site |
| GET | `/alerts` | Recent regional alerts (`skip`, `limit`, `hazard_type`, `include_past`) |
| GET | `/geo/countries` | Offline IGAD boundary GeoJSON |
| GET | `/sources` | Data source citations and licences |

Full details are in [docs/api.md](docs/api.md).

## Refreshing the archive

Maintainers can rebuild the vendored files. These commands contact public open-data services; the application itself still does not.

```bash
python scripts/download_open_data.py
python scripts/analyze_climate.py
```

Read [docs/data.md](docs/data.md) first. The download script has known limits.

## Tests

```bash
cd backend
../.venv/bin/python -m pytest
```

The tests cover SPI, flood scoring, river checks, risk classes, alert text, the offline API, and restart behaviour. There are no frontend tests. GitHub Actions runs the backend tests and the frontend build on every pull request.

## Data sources

- Open-Meteo Historical Weather API, based on ERA5 / ERA5-Land (first seven sites)
- NASA POWER daily precipitation and temperature (remaining 27 sites)
- Open-Meteo Flood API, based on GloFAS river discharge
- Natural Earth 1:110m country boundaries

Citations and licence notes are in `data/catalog/sources.json` and [docs/data.md](docs/data.md).

## Documentation

- [docs/architecture.md](docs/architecture.md) — layers, modules, startup behaviour, database
- [docs/api.md](docs/api.md) — every endpoint, parameters, response shape
- [docs/data.md](docs/data.md) — files, columns, sources, rebuild steps
- [docs/methodology.md](docs/methodology.md) — drought, flood, and alert rules
- [docs/status.md](docs/status.md) — known outdated code and documentation
- [ROADMAP.md](ROADMAP.md) — history and next phases

## Limits

This is a monitoring and watch system built from open reanalysis and a global hydrological model. It does not replace national meteorological services, river gauges, or official warnings. It has no forecast and no notification delivery. See [docs/status.md](docs/status.md) for the full list.

## License

MIT. See `LICENSE`. Climate and boundary files remain under the terms of their original publishers.
