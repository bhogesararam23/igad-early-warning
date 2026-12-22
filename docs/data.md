# Data

## Runtime rule

After the archive is in the repository, the API and dashboard read local files only. Download scripts are maintainer tools.

## Climate

Files: `data/raw/climate/<location-id>.csv.gz`

Columns: `date`, `precipitation_sum`, `rain_sum`, `precipitation_hours`, `temperature_2m_max`, `temperature_2m_min`, `et0_fao_evapotranspiration`

Source: Open-Meteo Historical Weather API, ERA5 family. Period starts in 1994 so the climatology has thirty years before the recent assessment window.

## River discharge

Files: `data/raw/discharge/<location-id>.csv.gz`

Columns: `date`, `river_discharge`

Source: Open-Meteo Flood API, GloFAS v4. Discharge is stored only for sites where a nearby channel returns a meaningful series. Settlement coordinates are not always on the model river, so the download step can snap by 0.1°.

## Boundaries

`data/geo/igad_countries.geojson` is a filtered extract of Natural Earth 1:110m Admin 0 countries, public domain.

## Processed outputs

`scripts/analyze_climate.py` writes:

- `data/processed/<location-id>/analysis.json`
- `data/processed/snapshot.json`

## Citation

Zippenfenig, P. (2023). Open-Meteo.com Weather API. Zenodo. https://doi.org/10.5281/ZENODO.7970649

Hersbach, H. et al. (2023). ERA5 hourly data on single levels from 1940 to present. Copernicus Climate Change Service.

GloFAS river discharge, Copernicus Emergency Management Service.

Natural Earth. Free vector and raster map data @ naturalearthdata.com.
