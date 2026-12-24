import json
from functools import lru_cache
from pathlib import Path

from app.config import settings


def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    return _read_json(settings.DATA_DIR / "catalog" / "locations.json")


@lru_cache(maxsize=1)
def load_sources() -> dict:
    return _read_json(settings.DATA_DIR / "catalog" / "sources.json")


@lru_cache(maxsize=1)
def load_snapshot() -> dict:
    path = settings.DATA_DIR / "processed" / "snapshot.json"
    if not path.exists():
        raise FileNotFoundError("Processed snapshot is missing. Run scripts/analyze_climate.py.")
    return _read_json(path)


@lru_cache(maxsize=1)
def load_validation() -> dict:
    return _read_json(settings.DATA_DIR / "processed" / "validation.json")


@lru_cache(maxsize=64)
def load_analysis(location_id: str) -> dict:
    path = settings.DATA_DIR / "processed" / location_id / "analysis.json"
    if not path.exists():
        raise FileNotFoundError(f"No analysis found for {location_id}")
    return _read_json(path)


@lru_cache(maxsize=1)
def load_geojson() -> dict:
    return _read_json(settings.DATA_DIR / "geo" / "igad_countries.geojson")


def catalog_locations() -> list[dict]:
    return load_catalog()["locations"]


def catalog_location(location_id: str) -> dict | None:
    for location in catalog_locations():
        if location["id"] == location_id:
            return location
    return None


def clear_caches() -> None:
    load_catalog.cache_clear()
    load_sources.cache_clear()
    load_snapshot.cache_clear()
    load_validation.cache_clear()
    load_analysis.cache_clear()
    load_geojson.cache_clear()
