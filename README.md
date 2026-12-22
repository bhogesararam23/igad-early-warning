# IGAD Early Warning

Open-source drought and flood early warning for the IGAD region: Djibouti, Eritrea, Ethiopia, Kenya, Somalia, South Sudan, Sudan, and Uganda.

The running system is offline. It reads climate, river-discharge, and boundary files stored in this repository. No API key, hosted model, or live weather service is required to start the dashboard.

## What it does

- Monitors 34 settlements across all eight IGAD member states
- Classifies drought with SPI-1 and SPI-3 against a 1994–2023 climatology
- Classifies flood watch from local rainfall percentiles and, where a river channel is available, GloFAS discharge percentiles
- Writes plain-language alerts from the assessment itself
- Shows a regional map, location time series, and the open-data methodology

The risk class comes from the vendored observations and the published method. Alert text only explains that result.

## Quick start

Python 3.12+ and Node.js 20+ are enough. PostgreSQL and Docker are optional leftovers from the first prototype and are no longer required.

```bash
# from the repository root
python -m pip install -r backend/requirements.txt
cd frontend && npm install && cd ..

# API
cd backend
python -m uvicorn app.main:app --reload --port 8000

# UI, in a second terminal
cd frontend
npm run dev
```

Clone from `https://github.com/bhogesararam23/igad-early-warning.git`. Open `http://localhost:5173`. The Vite dev server proxies `/api` to the local FastAPI process.

## Repository layout

```
data/catalog/        Location list and source citations
data/raw/            Vendored daily climate and river-discharge archives
data/processed/      Climatology, SPI series, and the current snapshot
data/geo/            Offline IGAD country boundaries
scripts/             Download, boundary filter, and analysis
backend/             FastAPI service over the local archive
frontend/            React dashboard
docs/                Architecture, methodology, and data notes
```

## Refreshing the archive

Maintainers can rebuild the vendored files. These commands contact public open-data services; the application itself still does not.

```bash
python scripts/download_open_data.py
python scripts/analyze_climate.py
```

## Tests

```bash
cd backend
python -m pytest
```

## Data sources

- Open-Meteo Historical Weather API, based on ERA5 / ERA5-Land
- NASA POWER daily precipitation and temperature
- Open-Meteo Flood API, based on GloFAS river discharge
- Natural Earth 1:110m country boundaries

Citations and licence notes are in `data/catalog/sources.json` and `docs/data.md`.

## Limits

This is a monitoring and watch system built from open reanalysis and a global hydrological model. It does not replace national meteorological services, river gauges, or official warnings.

## License

MIT. See `LICENSE`. Climate and boundary files remain under the terms of their original publishers.
