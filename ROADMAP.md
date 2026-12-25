# Roadmap

This file records where the project came from, what works now, and what comes next.

## Past

| Stage | What changed |
| --- | --- |
| Initial prototype | FastAPI backend, PostgreSQL, React dashboard, rule-based drought and flood calculators, Open-Meteo and GloFAS download foundations, Gemini alert text. |
| Data hardening | Switched to SciPy for SPI, batched open-data downloads to survive rate limits, fixed timezone and seed bugs. |
| Offline pivot | Removed live API and Gemini calls at runtime. Vendored climate and discharge archives, an IGAD location catalog, and Natural Earth boundaries. |
| Offline dashboard | Rebuilt the UI around the regional snapshot, the offline map, and per-location analysis. SQLite replaced PostgreSQL. |

The full detail is in `git log`. Known outdated code and leftovers are listed in [docs/status.md](docs/status.md).

## Present

The running system is offline. It needs Python and Node, plus files stored in the repository.

Working now:

- [x] 34 monitoring sites in all eight IGAD member states
- [x] Vendored daily climate and river-discharge archives (1994–2026)
- [x] Drought classes from CHIRPS v3 rainfall and SPI-3, with SPI-1, SPI-6, and SPI-12 for context
- [x] Satellite vegetation as a second opinion on every drought level
- [x] Levels checked against recorded floods, drought emergencies, and vegetation
- [x] Local-percentile flood scoring from rainfall and GloFAS discharge
- [x] Flood outlook for the next five days, tested on past forecasts
- [x] River checks for dry cells, drifting records, stale values, and upstream model changes
- [x] Plain-language alert text from local templates
- [x] FastAPI service over SQLite and the processed snapshot
- [x] React dashboard: regional map, site list, location time series, alerts, methodology
- [x] Alembic migration matching the current models
- [x] Startup refresh: new dates are added and corrected results replaced, without duplicates
- [x] Backend tests for SPI, flood scoring, river checks, alerts, refresh, and the offline API
- [x] Download scripts that extend existing files
- [x] Alerts sorted by severity with filters, separate rain and river charts, a data-age notice, and a map usable by keyboard
- [x] CI that runs all tests and the frontend build

Known limits:

- New data is published daily on a separate branch, and a running dashboard does not load it by itself.
- The flood outlook covers five days and misses most floods. There is no drought forecast.
- There is no notification delivery, login, or operator workflow.
- Flood levels match recorded floods only weakly, except when a second rain source confirms them.
- See [docs/status.md](docs/status.md) for the full list.

## Future

### Phase 1 — Scheduled refresh and data quality

- [x] Download scripts that update existing files, use the current date, and cover ERA5 sites
- [x] Scheduled archive refresh and snapshot rebuild, on the `data-latest` branch
- [ ] Let a running dashboard switch to new data by itself
- [ ] Data freshness and completeness flags per site
- [ ] Automatic checks for gaps and long-term drift in rainfall records
- [ ] Refresh status in the API and dashboard

### Phase 2 — Better risk intelligence

- [x] Test drought and flood classes against recorded past events
- [x] Test rain upstream, soil wetness, season-aware ranks, and another rain source for floods; none was good enough to replace the method
- [x] Mark flood warnings that a second rain source confirms
- [x] A five-day flood outlook from open rainfall forecasts, tested on floods since 2021
- [ ] Test the outlook again on floods after 2026, because some floods since 2021 had already been used to test other methods
- [ ] River forecasts, once river data can be used again
- [x] Longer drought indices (SPI-6, SPI-12)
- [ ] Seasonal outlook where the thirty-year record supports it
- [ ] Confidence notes that state sample size and data source
- [ ] Combined hazard score with clear reasoning for every class

### Phase 3 — Warning workflow

- [ ] Alert acknowledgement, expiry, and history
- [ ] Site and country subscriptions
- [ ] Email or messenger delivery for alerts
- [ ] Multilingual warning text
- [ ] Better mobile layout and accessibility

### Phase 4 — Operations

- [ ] Structured logs and basic metrics
- [ ] Production deployment notes with backups
- [ ] Access control for operators

## Rules that stay fixed

1. Runtime reads local files only; no keys, no live weather or model APIs.
2. The data and the published method set the risk class. Text only explains it.
3. Every method change is documented in `docs/methodology.md` and covered by tests.
