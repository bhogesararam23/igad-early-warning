# Contributing

This project stays fully open and offline at runtime.

1. Keep secrets and API keys out of the repository.
2. Do not add a runtime dependency on a hosted weather, flood, or language-model API.
3. If you refresh climate files, run `python scripts/download_open_data.py` and then `python scripts/analyze_climate.py`, and commit the resulting archive.
4. Add or adjust tests under `backend/tests` for any change to SPI, flood scoring, or alert text.
5. Document methodological changes in `docs/methodology.md`.
