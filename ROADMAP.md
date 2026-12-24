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
- [x] SPI-1 and SPI-3 drought classes from a 1994–2023 gamma climatology
- [x] Local-percentile flood scoring from rainfall and GloFAS discharge
- [x] Month-to-date SPI, so an unfinished month is not read as drought
- [x] River checks for dry cells, drifting records, stale values, and upstream model changes
- [x] Plain-language alert text from local templates
- [x] FastAPI service over SQLite and the processed snapshot
- [x] React dashboard: regional map, site list, location time series, alerts, methodology
- [x] Alembic migration matching the current models
- [x] Startup refresh: new dates are added and corrected results replaced, without duplicates
- [x] Backend tests for SPI, flood scoring, river checks, alerts, refresh, and the offline API
- [x] CI that runs backend tests and the frontend build

Known limits:

- The snapshot is refreshed by a maintainer, not on a schedule.
- The download script does not refresh cached files and never fetches ERA5.
- There is no forecast, only a watch based on the latest observations.
- There is no notification delivery, login, or operator workflow.
- Scores are compared against local percentiles, not calibrated against past events.
- See [docs/status.md](docs/status.md) for the full list.

## Future

### Phase 1 — Scheduled refresh and data quality

- [ ] Download script that updates existing files, uses the current date, and covers ERA5 sites
- [ ] Scheduled archive refresh and snapshot rebuild
- [ ] Data freshness and completeness flags per site
- [ ] Checks for gaps, mixed sources, and long-term drift in rainfall records
- [ ] Refresh status in the API and dashboard

### Phase 2 — Better risk intelligence

- [ ] Calibrate drought and flood classes against recorded past events
- [ ] Season-aware flood ranks and longer drought indices (SPI-6, SPI-12)
- [ ] Seasonal outlook where the thirty-year record supports it
- [ ] Confidence notes that state sample size and data source
- [ ] Combined hazard score with clear reasoning for every class

### Phase 3 — Warning workflow

- [ ] Alert acknowledgement, expiry, and history
- [ ] Site and country subscriptions
- [ ] Email or messenger delivery for alerts
- [ ] Multilingual warning text
- [ ] Separate rain and river charts, alerts sorted by severity
- [ ] Better mobile layout and accessibility

### Phase 4 — Operations

- [ ] Structured logs and basic metrics
- [ ] Production deployment notes with backups
- [ ] Access control for operators

## Rules that stay fixed

1. Runtime reads local files only; no keys, no live weather or model APIs.
2. The data and the published method set the risk class. Text only explains it.
3. Every method change is documented in `docs/methodology.md` and covered by tests.
