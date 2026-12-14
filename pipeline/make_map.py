"""Simplify the DataMeet India states GeoJSON into a small web asset.

Source: https://github.com/datameet/maps (website/docs/data/geojson/states.geojson)
by the DataMeet India community, CC BY 4.0. Each feature gets a `kcc`
property holding the state name as it appears in the KCC data.

  python -m pipeline.make_map /path/to/states.geojson
"""
import json
import sys
from pathlib import Path

from shapely.geometry import mapping, shape

OUT = Path(__file__).resolve().parent.parent / "web" / "india_states.geojson"
TOLERANCE = 0.02  # degrees, about 2 km: plenty for a state-level choropleth

KCC_NAME = {
    "Andaman & Nicobar Island": "A AND N ISLANDS",
    "Arunanchal Pradesh": "ARUNACHAL PRADESH",
    "Dadara & Nagar Havelli": "DADRA AND NAGAR HAVELI",
    "Daman & Diu": "DAMAN AND DIU",
    "Jammu & Kashmir": "JAMMU AND KASHMIR",
    "Jharkhand": "JHARKAND",
    "NCT of Delhi": "DELHI",
    "Tamil Nadu": "TAMILNADU",
}


def rnd(c):
    if isinstance(c[0], (int, float)):
        return [round(c[0], 3), round(c[1], 3)]
    return [rnd(x) for x in c]


def main(src: str) -> None:
    g = json.load(open(src, encoding="utf-8"))
    feats = []
    for f in g["features"]:
        name = f["properties"]["ST_NM"]
        geom = shape(f["geometry"]).simplify(TOLERANCE, preserve_topology=True)
        gm = mapping(geom)
        feats.append(
            {
                "type": "Feature",
                "properties": {"name": name, "kcc": KCC_NAME.get(name, name.upper())},
                "geometry": {"type": gm["type"], "coordinates": rnd(gm["coordinates"])},
            }
        )
    OUT.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))
    print(OUT, f"{OUT.stat().st_size/1e3:.0f} kB", len(feats), "states")


if __name__ == "__main__":
    main(sys.argv[1])
