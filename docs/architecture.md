# Architecture

The system has four layers.

1. **Vendored archive.** Daily precipitation, temperature, and reference evapotranspiration live in `data/raw/climate`. River discharge lives in `data/raw/discharge`. Country outlines live in `data/geo`.
2. **Analysis.** `scripts/analyze_climate.py` builds monthly totals, SPI series, local percentiles, and `data/processed/snapshot.json`.
3. **API.** FastAPI reads the processed files, stores locations, assessments, and alerts in SQLite, and serves JSON. Startup does not call any external host.
4. **Dashboard.** React reads the API through a same-origin `/api` proxy and draws the map from the local GeoJSON.

SQLite replaces the earlier PostgreSQL requirement so a clone can run with only Python and Node. The database file is created at `data/igad.db` and is gitignored.

Alert text is composed in process from templates. The previous Gemini and Open-Meteo runtime clients were removed because they made the warning depend on keys and network access.
