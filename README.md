# IGAD Early Warning

[![CI](https://github.com/bhogesararam23/igad-early-warning/actions/workflows/ci.yml/badge.svg)](https://github.com/bhogesararam23/igad-early-warning/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Open-source drought and flood monitoring for the eight IGAD countries: Djibouti, Eritrea, Ethiopia, Kenya, Somalia, South Sudan, Sudan, and Uganda.

It turns thirty years of open climate data into one risk level per site, shows the numbers behind each level, and runs entirely offline.

![Regional overview with risk counts, a map of 34 sites, and the site list](docs/images/overview.webp)

> [!IMPORTANT]
> This is a working prototype, not an official warning service. Its thresholds have not been checked against recorded droughts and floods, and its data stops at 15 December 2026. Always follow your national meteorological service. The open problems are listed in [Status and known gaps](docs/status.md).

## What it does

- **Monitors 34 sites**, from Port Sudan to Kampala, with daily data since 1994.
- **Classifies drought** with the Standardized Precipitation Index (SPI), comparing recent rain with what is normal for that place and season.
- **Classifies floods** by how unusual the latest rain and river flow are in the site's own record.
- **Rejects bad river data** and says why, instead of showing a misleading level.
- **Writes plain-language alerts** from templates, with a suggested action.
- **Works without a network.** No API key, account, cloud service, or language model.

## Screenshots

| One site in detail | Alerts |
| --- | --- |
| [![Gambela site page with statistics, charts, and an extreme drought alert](docs/images/site-gambela.webp)](docs/images/site-gambela.webp) | [![List of regional drought alerts](docs/images/alerts.webp)](docs/images/alerts.webp) |

The [user guide](docs/user-guide.md) walks through every screen.

## Quick start

You need Python 3.12 or newer and Node.js 20 or newer.

```bash
git clone https://github.com/bhogesararam23/igad-early-warning.git
cd igad-early-warning

python -m venv .venv
.venv/bin/pip install -r backend/requirements.txt    # Windows: .venv\Scripts\pip
cd frontend && npm install && cd ..
```

Start the API:

```bash
cd backend
../.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

Start the dashboard in a second terminal, then open `http://localhost:5173`:

```bash
cd frontend
npm run dev
```

The first start creates a small SQLite database at `data/igad.db`. All climate data is already in the repository.

## How it works

```mermaid
flowchart LR
    A[Open data services] -->|download script, run by a maintainer| B[(Raw archive<br/>data/raw)]
    B -->|analysis script| C[(Processed results<br/>data/processed)]
    C --> D[FastAPI service<br/>and SQLite]
    D --> E[React dashboard]
```

Only the download script uses the network. Everything to its right runs from files in this repository.

| Hazard | Compared with | Moderate | High | Extreme |
| --- | --- | --- | --- | --- |
| Drought | SPI over three months | −0.5 or below | −1.0 or below | −1.5 or below |
| Flood | Percentile in the site's own daily record | 95th | 99th | 99.9th |

The site's level is the worse of the two. [Methodology](docs/methodology.md) explains the calculation, the river checks, and how often each level occurs.

## Current snapshot

Data to 15 December 2026, analysed on 24 December 2026:

| Low | Moderate | High | Extreme |
| --- | --- | --- | --- |
| 24 | 6 | 3 (Malakal, Wau, Moroto) | 1 (Gambela) |

All ten active alerts are for drought.

## Documentation

| Document | Read it to |
| --- | --- |
| [User guide](docs/user-guide.md) | Learn the dashboard and what the numbers mean |
| [Status and known gaps](docs/status.md) | See what is missing, uncertain, or fragile |
| [Methodology](docs/methodology.md) | Understand how each risk level is computed |
| [Architecture](docs/architecture.md) | See how the parts fit together |
| [Code guide](docs/code-guide.md) | Find your way around the source and make a change |
| [API reference](docs/api.md) | Use the JSON API |
| [Data](docs/data.md) | Check sources, files, and rebuild steps |
| [Roadmap](ROADMAP.md) | See what is planned |
| [Contributing](CONTRIBUTING.md) | Send a change |

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest
cd frontend && npm run build
```

GitHub Actions runs both on every pull request. The dashboard has no automated tests yet.

## Data and license

The code is released under the [MIT License](LICENSE). The data keeps its publishers' terms:

- **ERA5 through Open-Meteo:** climate for 7 sites
- **NASA POWER:** climate for 27 sites
- **GloFAS through Open-Meteo:** river flow for 13 sites
- **Natural Earth:** country boundaries, public domain

Open-Meteo offers its free service for non-commercial use, so check its terms before using this archive commercially. Citations are in [Data](docs/data.md). Boundaries on the map come from Natural Earth and do not express a position on any territory.
