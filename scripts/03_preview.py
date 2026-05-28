"""
Stage 3: render draft figures from the processed GeoPackage.

These PNGs are not the portfolio deliverable; the deliverable is the QGIS print
layout. They exist so the analysis can be checked at a glance and so the QGIS
styling has an exact reference to match, including the bivariate color matrix
used for the gap map. The hex values below are the Stevens bivariate palette and
are the same values to enter in the QGIS categorized renderer.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import geopandas as gpd

ROOT = Path(__file__).resolve().parent.parent
GPKG = ROOT / "data" / "processed" / "dc_cooling_access.gpkg"
OUT = ROOT / "layout"
OUT.mkdir(exist_ok=True)

# Stevens 3x3 bivariate palette, keyed by biv_class = (vul-1)*3 + acc.
# acc 1 = least access, vul 3 = most vulnerable, so class 7 is the alert corner.
BIV = {1: "#e8e8e8", 2: "#ace4e4", 3: "#5ac8c8",
       4: "#dfb0d6", 5: "#a5add3", 6: "#5698b9",
       7: "#be64ac", 8: "#8c62aa", 9: "#3b4994"}


def access_map():
    tracts = gpd.read_file(GPKG, layer="tracts")
    served = gpd.read_file(GPKG, layer="walk_served_area")
    centers = gpd.read_file(GPKG, layer="cooling_centers")
    fig, ax = plt.subplots(figsize=(8, 9))
    tracts.boundary.plot(ax=ax, color="#bbbbbb", linewidth=0.4)
    served.plot(ax=ax, color="#5ac8c8", alpha=0.45, edgecolor="none")
    centers.plot(ax=ax, color="#222222", markersize=10)
    ax.set_title("15-minute pedestrian reach of DC cooling centers")
    ax.set_axis_off()
    fig.savefig(OUT / "preview_access.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def vulnerability_map():
    tracts = gpd.read_file(GPKG, layer="tracts")
    fig, ax = plt.subplots(figsize=(8, 9))
    tracts.plot(ax=ax, column="hvi", scheme="quantiles", k=5,
                cmap="YlOrRd", legend=True, edgecolor="white", linewidth=0.2)
    ax.set_title("Heat-vulnerability index by tract")
    ax.set_axis_off()
    fig.savefig(OUT / "preview_vulnerability.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def bivariate_map():
    tracts = gpd.read_file(GPKG, layer="tracts")
    tracts["col"] = tracts["biv_class"].map(BIV)
    fig, ax = plt.subplots(figsize=(8, 9))
    tracts.plot(ax=ax, color=tracts["col"], edgecolor="white", linewidth=0.2)
    ax.set_title("Access (blue) by vulnerability (red): gaps are magenta")
    ax.set_axis_off()
    # 3x3 legend
    leg = fig.add_axes([0.66, 0.12, 0.2, 0.2])
    for v in (1, 2, 3):
        for a in (1, 2, 3):
            leg.add_patch(plt.Rectangle((a, v), 1, 1,
                          color=BIV[(v - 1) * 3 + a]))
    leg.set_xlim(1, 4)
    leg.set_ylim(1, 4)
    leg.set_xlabel("more access →", fontsize=7)
    leg.set_ylabel("more vulnerable →", fontsize=7)
    leg.set_xticks([])
    leg.set_yticks([])
    fig.savefig(OUT / "preview_bivariate.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    access_map()
    vulnerability_map()
    bivariate_map()
    print("Preview figures written to layout/")
