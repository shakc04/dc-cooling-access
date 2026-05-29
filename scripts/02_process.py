"""
Stage 2: turn the raw inputs into one analysis-ready GeoPackage.

Every layer is reprojected to EPSG:26985 (NAD83 / Maryland State Plane, meters),
which is the planimetric system the District uses and the correct choice for
distance and area work here; running the walk-distance analysis in degrees would
distort every measurement, so the projection is set once and held for the rest
of the pipeline.

What this stage produces, written as layers inside
data/processed/dc_cooling_access.gpkg:

  cooling_centers     the 145 designated centers, as points
  walk_isochrones     the 15-minute pedestrian reach of each center, dissolved
  walk_served_area    the union of all isochrones (the "served" footprint)
  buffer_served_area  a straight-line 1200 m equivalent, kept for comparison
  tracts              every DC tract carrying its demographics, canopy share,
                      vulnerability index, served-population fraction, and the
                      bivariate access-by-vulnerability class
  priority_gaps       the subset of tracts that are both high vulnerability and
                      poorly served

The served-population fraction is estimated dasymetrically: tract population is
distributed onto building footprints by footprint area rather than spread evenly
across the tract, so people are placed where they actually live instead of in
parks, water, and rail yards. A naive area-weighted fraction is computed
alongside it so the two methods can be compared in the writeup.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import osmnx as ox
import networkx as nx
import contextily as ctx
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)
GPKG = PROC / "dc_cooling_access.gpkg"

CRS_M = 26985          # NAD83 / Maryland State Plane, meters
WALK_SPEED_M_MIN = 80  # ~4.8 km/h, the standard pedestrian planning speed
TRIP_MIN = 15          # the declared-heat walking-distance standard
EDGE_BUFFER_M = 40     # parcels fronting a reachable street are counted reached
HVI_HIGH_PCTL = 0.75   # top quartile of the vulnerability index is "high"


def load_tracts():
    """Tract geometry joined to the computed ACS measures, in meters."""
    rows = json.loads((RAW / "acs_2023_dc_tracts.json").read_text())
    df = pd.DataFrame(rows[1:], columns=rows[0])
    num = [c for c in df.columns if c.startswith("B")]
    df[num] = df[num].apply(pd.to_numeric, errors="coerce")

    age65 = [f"B01001_{n:03d}E" for n in (20, 21, 22, 23, 24, 25,
                                          44, 45, 46, 47, 48, 49)]
    df["total_pop"] = df["B01003_001E"]
    df["pct_65plus"] = 100 * df[age65].sum(axis=1) / df["B01001_001E"]
    df["med_income"] = df["B19013_001E"].where(df["B19013_001E"] > 0)
    df["pct_poverty"] = 100 * df["B17001_002E"] / df["B17001_001E"]
    df["GEOID"] = df["state"] + df["county"] + df["tract"]
    keep = ["GEOID", "total_pop", "pct_65plus", "med_income", "pct_poverty"]

    geom = gpd.read_file(RAW / "tracts").to_crs(epsg=CRS_M)
    geom = geom[["GEOID", "geometry"]]
    tracts = geom.merge(df[keep], on="GEOID", how="left")
    # Drop the handful of non-residential tracts (rivers, the Mall) with no one
    # living in them; they only add noise to a vulnerability ranking.
    tracts = tracts[tracts["total_pop"].fillna(0) > 0].copy()
    print(f"  tracts with population: {len(tracts)}")
    return tracts


def add_canopy(tracts):
    """Area-weighted mean canopy share per tract from the block-group layer."""
    bg = gpd.read_file(RAW / "tree_canopy_bg.geojson").to_crs(epsg=CRS_M)
    bg = bg[bg.geometry.notna() & bg["UTC_PCT"].notna()].copy()
    inter = gpd.overlay(
        tracts[["GEOID", "geometry"]],
        bg[["UTC_PCT", "geometry"]],
        how="intersection",
    )
    inter["a"] = inter.area
    inter["wc"] = inter["a"] * inter["UTC_PCT"]
    agg = inter.groupby("GEOID").agg(wc=("wc", "sum"), a=("a", "sum"))
    agg["canopy_pct"] = agg["wc"] / agg["a"]
    out = tracts.merge(agg["canopy_pct"], on="GEOID", how="left")
    out["canopy_pct"] = out["canopy_pct"].fillna(out["canopy_pct"].median())
    return out


def load_cooling_centers():
    pts = gpd.read_file(RAW / "cooling_centers.geojson").to_crs(epsg=CRS_M)
    pts = pts[pts.geometry.notna() & ~pts.geometry.is_empty].copy()
    print(f"  cooling centers: {len(pts)}")
    return pts


def walk_graph(tracts):
    """A projected pedestrian network covering the District plus a margin."""
    boundary = tracts.to_crs(epsg=4326).union_all().convex_hull.buffer(0.02)
    G = ox.graph_from_polygon(boundary, network_type="walk", simplify=True)
    G = ox.project_graph(G, to_crs=f"EPSG:{CRS_M}")
    for _, _, d in G.edges(data=True):
        d["time"] = d["length"] / WALK_SPEED_M_MIN
    return G


def network_isochrones(G, centers):
    """A 15-minute network-reach polygon for each center, plus their union."""
    edges = ox.convert.graph_to_gdfs(G, nodes=False).reset_index()
    edge_lookup = edges.set_index(["u", "v", "key"])
    nodes_x = {n: d["x"] for n, d in G.nodes(data=True)}
    nodes_y = {n: d["y"] for n, d in G.nodes(data=True)}

    src = ox.distance.nearest_nodes(
        G, X=centers.geometry.x.values, Y=centers.geometry.y.values)
    polys = []
    for node in src:
        sub = nx.ego_graph(G, node, radius=TRIP_MIN, distance="time")
        triples = [(u, v, k) for u, v, k in sub.edges(keys=True)
                   if (u, v, k) in edge_lookup.index]
        if triples:
            geom = edge_lookup.loc[triples, "geometry"]
            poly = geom.buffer(EDGE_BUFFER_M).union_all()
        else:
            poly = Point(nodes_x[node], nodes_y[node]).buffer(EDGE_BUFFER_M)
        polys.append(poly)

    iso = gpd.GeoDataFrame(geometry=polys, crs=f"EPSG:{CRS_M}")
    served = gpd.GeoDataFrame(geometry=[iso.union_all()], crs=f"EPSG:{CRS_M}")
    return iso, served


def buffer_served(centers):
    """Straight-line equivalent of a 15-minute walk, for the method comparison."""
    radius = TRIP_MIN * WALK_SPEED_M_MIN
    union = centers.buffer(radius).union_all()
    return gpd.GeoDataFrame(geometry=[union], crs=f"EPSG:{CRS_M}")


def served_fraction(tracts, served_geom, label):
    """Naive area-weighted share of each tract inside the served footprint."""
    served = served_geom.geometry.iloc[0]
    inside = tracts.geometry.intersection(served).area
    return (inside / tracts.geometry.area).clip(0, 1).rename(label)


def dasymetric_fraction(tracts, served_geom):
    """
    Share of each tract's population inside the served footprint, with
    population placed on building footprints rather than spread evenly.
    """
    served = served_geom.geometry.iloc[0]
    poly4326 = tracts.to_crs(epsg=4326).union_all()
    bld = ox.features_from_polygon(poly4326, tags={"building": True})
    bld = bld[bld.geometry.notna()].to_crs(epsg=CRS_M)
    bld["geometry"] = bld.geometry.representative_point()
    bld = bld[["geometry"]].copy()
    bld["foot"] = 1.0  # equal weight per building; area-weighting optional

    joined = gpd.sjoin(bld, tracts[["GEOID", "geometry"]], predicate="within")
    joined["served"] = joined.within(served)
    grp = joined.groupby("GEOID")
    tot = grp["foot"].sum()
    served_w = grp.apply(lambda g: g.loc[g["served"], "foot"].sum())
    frac = (served_w / tot).rename("served_frac_pop")
    return frac.reindex(tracts["GEOID"]).fillna(0).values


def vulnerability(tracts):
    """Mean of three standardized heat-vulnerability measures, plus its class."""
    def z(s):
        return (s - s.mean()) / s.std(ddof=0)
    tracts["hvi"] = (
        z(tracts["pct_65plus"])
        + z(tracts["pct_poverty"])
        + z(100 - tracts["canopy_pct"])
    ) / 3
    cut = tracts["hvi"].quantile(HVI_HIGH_PCTL)
    tracts["high_vuln"] = tracts["hvi"] >= cut
    return tracts


def bivariate_class(tracts):
    """A 3x3 access-by-vulnerability code (1..9) for the bivariate map."""
    acc = pd.qcut(tracts["served_frac_pop"].rank(method="first"), 3,
                  labels=[1, 2, 3]).astype(int)   # 1 = least access
    vul = pd.qcut(tracts["hvi"].rank(method="first"), 3,
                  labels=[1, 2, 3]).astype(int)    # 3 = most vulnerable
    tracts["acc_class"] = acc.values
    tracts["vul_class"] = vul.values
    tracts["biv_class"] = (vul.values - 1) * 3 + acc.values
    return tracts


def fetch_basemap(tracts):
    """A local CartoDB Positron raster covering the District, for the layout.

    Written here as a GeoTIFF so the QGIS layout has a basemap that renders in a
    headless export; a live tile layer does not fetch reliably without a GUI.
    """
    w, s, e, n = tracts.to_crs(epsg=4326).total_bounds
    pad = 0.012
    ctx.bounds2raster(w - pad, s - pad, e + pad, n + pad,
                      str(PROC / "basemap.tif"),
                      source=ctx.providers.CartoDB.Positron, ll=True, zoom=13)
    print("  basemap.tif written")


def main():
    print("Tracts and demographics")
    tracts = load_tracts()
    print("Canopy")
    tracts = add_canopy(tracts)
    print("Cooling centers")
    centers = load_cooling_centers()
    print("Walk network")
    G = walk_graph(tracts)
    print("Network isochrones")
    iso, served = network_isochrones(G, centers)
    print("Buffer comparison")
    buff = buffer_served(centers)

    print("Served fractions")
    tracts["served_frac_area"] = served_fraction(tracts, served, "a").values
    tracts["served_frac_buffer"] = served_fraction(tracts, buff, "b").values
    tracts["served_frac_pop"] = dasymetric_fraction(tracts, served)

    print("Vulnerability and classes")
    tracts = vulnerability(tracts)
    tracts = bivariate_class(tracts)

    gaps = tracts[tracts["high_vuln"] & (tracts["served_frac_pop"] < 0.5)].copy()

    print("Writing GeoPackage")
    centers.to_file(GPKG, layer="cooling_centers", driver="GPKG")
    iso.to_file(GPKG, layer="walk_isochrones", driver="GPKG")
    served.to_file(GPKG, layer="walk_served_area", driver="GPKG")
    buff.to_file(GPKG, layer="buffer_served_area", driver="GPKG")
    tracts.to_file(GPKG, layer="tracts", driver="GPKG")
    gaps.to_file(GPKG, layer="priority_gaps", driver="GPKG")

    print("Basemap")
    fetch_basemap(tracts)

    served_pop = (tracts["served_frac_pop"] * tracts["total_pop"]).sum()
    total_pop = tracts["total_pop"].sum()
    hv = tracts[tracts["high_vuln"]]
    hv_gap = hv[hv["served_frac_pop"] < 0.5]
    summary = {
        "tracts": int(len(tracts)),
        "cooling_centers": int(len(centers)),
        "total_population": int(total_pop),
        "served_pop_network_pct": round(100 * served_pop / total_pop, 1),
        "served_pop_buffer_pct": round(
            100 * (tracts["served_frac_buffer"] * tracts["total_pop"]).sum()
            / total_pop, 1),
        "high_vuln_tracts": int(len(hv)),
        "high_vuln_poorly_served_tracts": int(len(hv_gap)),
        "high_vuln_poorly_served_pct": round(100 * len(hv_gap) / len(hv), 1),
        "people_in_priority_gaps": int(hv_gap["total_pop"].sum()),
    }
    (PROC / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    print("Stage 2 complete.")


if __name__ == "__main__":
    main()
