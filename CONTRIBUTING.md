# Contributing

New here? Read the [Code guide](docs/code-guide.md) first, and pick something from [Status and known gaps](docs/status.md).

This project stays fully open and offline at runtime.

1. Keep secrets and API keys out of the repository.
2. Do not add a runtime dependency on a hosted weather, flood, or language-model API.
3. If you refresh climate files, follow the [rebuild steps](docs/data.md#rebuild-steps) and commit the resulting archive.
4. Add or adjust tests under `backend/tests` for any change to SPI, flood scoring, startup persistence, or alert text.
5. Document methodological changes in `docs/methodology.md`, and run `scripts/validate_levels.py` before and after so the effect is known. Do not tune a threshold on the same events that test it.
6. Update `docs/status.md` when you fix or find an outdated item, and `ROADMAP.md` when a phase item is done.

If you change the dashboard, update the screenshots in `docs/images`.

Before a change, run all tests and the frontend build:

```bash
cd backend && ../.venv/bin/python -m pytest
cd frontend && npm test && npm run build
```
