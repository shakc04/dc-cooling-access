"""
Stage 1: acquire every input layer the analysis depends on.

Pulls the four source datasets into data/raw/ in their native geographic
coordinates (EPSG:4326). Nothing here is reprojected or modified; reprojection
to the District's planimetric system happens in stage 2 so that the raw files
remain faithful copies of what the providers publish.

Sources:
  1. DC cooling centers           ArcGIS FeatureServer (Open Data DC)
  2. Tree canopy by block group   ArcGIS FeatureServer (DC GIS)
  3. ACS 2023 5-year demographics Census Bureau Data API (needs a free key)
  4. Census tract boundaries      TIGER/Line cartographic boundary file
"""

import io
import os
import json
import zipfile
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

COOLING_URL = (
    "https://services.arcgis.com/neT9SoYxizqTHZPH/arcgis/rest/services/"
    "DC_Cooling_Centers_View/FeatureServer/1/query"
)
CANOPY_URL = (
    "https://maps2.dcgis.dc.gov/DCGIS/rest/services/DCGIS_DATA/"
    "Urban_Tree_Canopy/FeatureServer/3/query"
)
TIGER_TRACTS_ZIP = (
    "https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_11_tract_500k.zip"
)
CENSUS_API = "https://api.census.gov/data/2023/acs/acs5"

# ACS variables. The 65-and-over share is assembled from the twelve age
# brackets above 65 in table B01001 because the API exposes age only as
# bracketed counts, not as a single "65 plus" total.
AGE_65_PLUS = [f"B01001_{n:03d}E" for n in (20, 21, 22, 23, 24, 25,
                                            44, 45, 46, 47, 48, 49)]
ACS_VARS = [
    "B01003_001E",   # total population
    "B01001_001E",   # age universe
    "B19013_001E",   # median household income
    "B17001_001E",   # poverty universe
    "B17001_002E",   # income in past 12 months below poverty level
] + AGE_65_PLUS


def fetch_arcgis_geojson(url, out_fields="*", out_path=None, where="1=1"):
    """Page through an ArcGIS FeatureServer query and write one GeoJSON file."""
    features = []
    offset = 0
    page = 1000
    while True:
        params = {
            "where": where,
            "outFields": out_fields,
            "outSR": 4326,
            "f": "geojson",
            "resultOffset": offset,
            "resultRecordCount": page,
        }
        r = requests.get(url, params=params, timeout=120)
        r.raise_for_status()
        payload = r.json()
        batch = payload.get("features", [])
        features.extend(batch)
        if len(batch) < page:
            break
        offset += page
    fc = {"type": "FeatureCollection", "features": features}
    out_path.write_text(json.dumps(fc))
    print(f"  {out_path.name}: {len(features)} features")
    return len(features)


def fetch_cooling_centers():
    print("Cooling centers")
    fetch_arcgis_geojson(COOLING_URL, out_path=RAW / "cooling_centers.geojson")


def fetch_canopy():
    print("Tree canopy by block group")
    fields = "GEOID,UTC_PCT,BLD_PCT,TO_IA_PCT"
    fetch_arcgis_geojson(CANOPY_URL, out_fields=fields,
                         out_path=RAW / "tree_canopy_bg.geojson")


def fetch_tracts():
    print("Census tract boundaries (TIGER)")
    r = requests.get(TIGER_TRACTS_ZIP, timeout=120)
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        z.extractall(RAW / "tracts")
    print(f"  extracted to {RAW / 'tracts'}")


def fetch_acs():
    print("ACS 2023 5-year demographics")
    key = os.environ.get("CENSUS_API_KEY")
    if not key:
        env = Path(__file__).resolve().parent.parent / ".env"
        if env.exists():
            for line in env.read_text().splitlines():
                if line.startswith("CENSUS_API_KEY="):
                    key = line.split("=", 1)[1].strip()
    if not key or key == "your_key_here":
        raise SystemExit(
            "  No Census API key found. Request a free key at "
            "https://api.census.gov/data/key_signup.html and put it in a .env "
            "file as CENSUS_API_KEY=...")
    params = {
        "get": "NAME," + ",".join(ACS_VARS),
        "for": "tract:*",
        "in": "state:11",
        "key": key,
    }
    r = requests.get(CENSUS_API, params=params, timeout=120)
    r.raise_for_status()
    rows = r.json()
    (RAW / "acs_2023_dc_tracts.json").write_text(json.dumps(rows))
    print(f"  {len(rows) - 1} tracts")


if __name__ == "__main__":
    fetch_cooling_centers()
    fetch_canopy()
    fetch_tracts()
    fetch_acs()
    print("Stage 1 complete.")
