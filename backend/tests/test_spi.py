import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("analyze_climate", ROOT / "scripts" / "analyze_climate.py")
analyze = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyze)


def test_spi_is_negative_for_dry_month():
    params = analyze.gamma_parameters([10, 20, 30, 40, 50, 60, 70, 80, 90, 15, 25, 35])
    spi = analyze.spi_from_params(5, params)
    assert spi is not None
    assert spi < 0


def test_drought_and_flood_classes():
    assert analyze.drought_class(-1.6) == "extreme"
    assert analyze.drought_class(-1.2) == "high"
    assert analyze.drought_class(-0.7) == "moderate"
    assert analyze.drought_class(0.2) == "low"
    assert analyze.flood_class(0.949) == "low"
    assert analyze.flood_class(0.95) == "moderate"
    assert analyze.flood_class(0.99) == "high"
    assert analyze.flood_class(0.999) == "extreme"
