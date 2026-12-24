"""Filter Natural Earth countries to the IGAD region for an offline map."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "geo" / "ne_110m_admin_0_countries.geojson"
TARGET = ROOT / "data" / "geo" / "igad_countries.geojson"

IGAD = {
    "Djibouti",
    "Eritrea",
    "Ethiopia",
    "Kenya",
    "Somalia",
    "Somaliland",
    "South Sudan",
    "Sudan",
    "Uganda",
}
NEIGHBORS = {
    "Egypt",
    "Libya",
    "Chad",
    "Central African Rep.",
    "Dem. Rep. Congo",
    "Rwanda",
    "Burundi",
    "Tanzania",
    "Yemen",
    "Saudi Arabia",
}


# Natural Earth abbreviates some names; the map and catalog use the full form.
ALIASES = {"S. Sudan": "South Sudan"}


def country_name(properties: dict) -> str:
    for key in ("NAME", "ADMIN", "NAME_LONG", "SOVEREIGNT"):
        value = properties.get(key)
        if value:
            return ALIASES.get(value, value)
    return ""


def main() -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    features = []
    for feature in source["features"]:
        name = country_name(feature.get("properties", {}))
        if name in IGAD or name in NEIGHBORS:
            features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "name": name,
                        "igad_member": name in IGAD,
                    },
                    "geometry": feature["geometry"],
                }
            )
    missing = (IGAD | NEIGHBORS) - {feature["properties"]["name"] for feature in features}
    if missing:
        raise SystemExit(f"Countries not found in the source file: {sorted(missing)}")
    TARGET.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Wrote {TARGET} with {len(features)} features")


if __name__ == "__main__":
    main()
