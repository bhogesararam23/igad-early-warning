# Contributing

This project stays fully open and offline at runtime.

1. Keep secrets and API keys out of the repository.
2. Do not add a runtime dependency on a hosted weather, flood, or language-model API.
3. If you refresh climate files, run `python scripts/download_open_data.py` and then `python scripts/analyze_climate.py`, and commit the resulting archive. Read `docs/data.md` first for the script limits.
4. Add or adjust tests under `backend/tests` for any change to SPI, flood scoring, startup persistence, or alert text.
5. Document methodological changes in `docs/methodology.md`.
6. Update `docs/status.md` when you fix or find an outdated item, and `ROADMAP.md` when a phase item is done.

Before a change, run the backend tests and the frontend build:

```bash
cd backend && ../.venv/bin/python -m pytest
cd frontend && npm run build
```
