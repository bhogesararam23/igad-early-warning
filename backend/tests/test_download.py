import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("download_open_data", ROOT / "scripts" / "download_open_data.py")
download = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(download)


def test_manifest_stays_correct_when_a_run_fails_half_way(monkeypatch, tmp_path):
    catalog = tmp_path / "locations.json"
    catalog.write_text(json.dumps({"locations": [{"id": "new"}, {"id": "kept"}]}))
    manifest = tmp_path / "manifest.json"
    old = {"climate": {"source": "open-meteo-era5"}, "discharge": None}
    manifest.write_text(json.dumps({"locations": {"new": old, "kept": old}}))
    monkeypatch.setattr(download, "CATALOG_PATH", catalog)
    monkeypatch.setattr(download, "MANIFEST_PATH", manifest)
    fetched = {"new": {"source": "nasa-power"}}
    monkeypatch.setattr(
        download, "download_power_climate", lambda location: fetched.pop(location["id"], {"cached": True})
    )

    def fail(_locations):
        raise RuntimeError("network down")

    monkeypatch.setattr(download, "download_discharge_batch", fail)
    with pytest.raises(RuntimeError):
        download.main()
    monkeypatch.setattr(download, "download_discharge_batch", lambda _locations: {})
    download.main()

    locations = json.loads(manifest.read_text())["locations"]
    assert locations["new"]["climate"]["source"] == "nasa-power"
    assert locations["kept"]["climate"]["source"] == "open-meteo-era5"
