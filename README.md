# Cooling-center access and heat vulnerability in Washington, D.C.

During a declared extreme-heat emergency the District of Columbia opens a network of designated cooling centers, and the question this project sets out to answer is a direct one, namely which residents are unable to reach one of those centers on foot within a reasonable amount of time, and whether the residents left outside walking range are also the residents who are most exposed to heat on other grounds such as advanced age, poverty, and an absence of tree canopy. The question is operationally meaningful, because a cooling center that sits beyond walking distance of the people who most need it is not, in any practical sense, available to them, and the residents least able to drive to relief or to afford air conditioning at home are frequently the same residents for whom a fifteen-minute walk through extreme heat is itself a danger.

The short answer is that the District is well covered as a whole, while a small number of tracts are both highly vulnerable and poorly served, and those tracts sit east of the Anacostia and in the near-northeast, which is where the heat-vulnerability literature would have located them in advance.

## The data

Four datasets, all public and all free, support the analysis. The cooling centers are published by [Open Data DC](https://opendata.dc.gov/datasets/DCGIS::cooling-centers-district-of-columbia) as a point layer of the city-designated sites, which include libraries, recreation centers, and senior centers that participate during heat emergencies, and the version used here holds 145 such points. The pedestrian network on which walking distance is measured is drawn from [OpenStreetMap](https://www.openstreetmap.org), retrieved as a walk-mode street graph for the District and a small surrounding margin so that walking routes near the boundary are not artificially cut off. The demographic measures come from the [American Community Survey 2023 five-year estimates](https://www.census.gov/programs-surveys/acs) at the census-tract level, retrieved through the Census Bureau Data API, and the tract geometry comes from the Bureau's 2023 cartographic boundary file. The canopy measure comes from the [Urban Tree Canopy 2020 assessment](https://opendata.dc.gov/datasets/DCGIS::urban-tree-canopy-by-census-block-group-in-2020) published by DC GIS at the block-group level, which is aggregated up to the tract by an area-weighted mean so that it lines up with the demographic data.

## Method

The project coordinate reference system is EPSG:26985, the NAD83 Maryland State Plane zone in meters, and the choice matters, because every distance and area computed in this analysis depends on it, and measuring a fifteen-minute walk or a tract area in unprojected degrees would distort the result in a way that grows with latitude and would quietly corrupt the whole study. Setting the projection correctly at the outset, and being able to explain why a planar metric system is required for distance work in a specific place, is treated here as part of the analysis itself.

Walking access is measured on the street network rather than as a straight-line radius. For each cooling center the nearest network node is located, every street segment reachable within fifteen minutes at a standard pedestrian speed of eighty meters per minute is collected, and those segments are buffered slightly and dissolved into a single reachable polygon, after which the polygons for all 145 centers are merged into one served footprint. A straight-line buffer of the same nominal distance is computed alongside it, because the comparison shows how much the simpler measure overstates access, and since people walk along streets rather than across rivers and through buildings, the network figure is the one the analysis relies on.

Rather than spreading each tract's population evenly across its area, which would put residents in parks, in open water, and on the National Mall, the analysis apportions population dasymetrically onto building footprints drawn from OpenStreetMap, so that the share of a tract counted as served depends on where people actually live. The served share is the fraction of a tract's building-weighted population that sits within the fifteen-minute network footprint.

Heat vulnerability is summarized as a single index built from three tract-level measures, the share of residents aged sixty-five and over, the share of residents below the poverty line, and the inverse of tree-canopy cover, each of which is standardized to a common scale and then averaged, with the tracts in the top quartile of the resulting index treated as the high-vulnerability group. The final map crosses access against vulnerability in a three-by-three bivariate classification, so that a single color conveys both how well a tract is served and how exposed its residents are, and the tracts that are at once least served and most vulnerable are flagged as the priority gaps.

## What the analysis finds

Across the District's 672,079 residents, an estimated 88.9 percent live within a fifteen-minute network walk of at least one designated cooling center, which means that coverage at the citywide scale is genuinely good. The straight-line buffer would have reported 95.5 percent, and the roughly six-and-a-half-point gap between the two figures is the cost of pretending that people walk in straight lines.

The local picture is where the gaps appear. Fifty-two tracts fall in the high-vulnerability quartile, and of those, four are also poorly served, meaning that fewer than half of their residents can reach a center on foot in fifteen minutes. Those four tracts hold about 10,403 people, they sit in Wards 7 and 5, and the most severe of them is a Ward 7 tract of 5,527 residents in which only an estimated four percent fall within walking range of any cooling center. The District is not broadly underserved. What the analysis isolates instead is a short list of four tracts where the residents who can least absorb a coverage gap are the ones living inside it, and those four tracts, not a diffuse citywide shortfall, are where additional cooling capacity would do the most good.

## Reproducing the analysis

The analysis runs in three Python stages, after which a fourth stage builds the QGIS project and the map. The environment is created with the pinned requirements,

    python3.13 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

a free Census API key is requested at https://api.census.gov/data/key_signup.html and saved as `CENSUS_API_KEY=...` in a file named `.env` in the repository root, and the three stages are then run in order,

    python scripts/01_download.py
    python scripts/02_process.py
    python scripts/03_preview.py

which download the four source datasets into `data/raw`, build the analysis-ready `data/processed/dc_cooling_access.gpkg`, and render the draft figures into `layout`. The QGIS project and the print layout are then built by `scripts/04_build_qgis.py`, which runs under the Python that ships inside QGIS, styles the GeoPackage layers, composes the layout, writes `dc_cooling_access.qgz`, and exports `layout/dc_cooling_access_gap.png`. The same steps done by hand in the QGIS interface, for anyone who would rather style the project interactively, are documented in `docs/QGIS_INSTRUCTIONS.md`.

## Limitations

The result is an estimate and depends on its inputs in ways worth stating plainly. The cooling-center layer records designated sites and not their hours or their capacity, so a site that is open only on certain afternoons is counted here as though it were always available. The canopy assessment dates to 2020 while the demographics are 2023 five-year estimates, and although canopy changes slowly the two are not from the same instant. Building footprints from OpenStreetMap are very complete across the District but are not guaranteed to be exhaustive, and the dasymetric step weights each building equally instead of by floor area, which is a reasonable simplification but not a precise population model. The fifteen-minute reach is built by buffering reachable street segments, which counts the parcels fronting a reachable street as reached and is therefore a slightly generous measure at the very edge of each isochrone. None of these caveats moves the headline conclusion, but each of them is a place where the estimate could be tightened with better data.

## Contents of the repository

The `scripts` folder holds the four pipeline stages, `data/processed` holds the GeoPackage that every map is drawn from and the basemap raster the layout sits on, `docs` holds the step-by-step QGIS layout instructions and the bivariate color reference, `layout` holds the draft preview figures, the bivariate legend, and the exported print layout `dc_cooling_access_gap.png`, and `dc_cooling_access.qgz` is the QGIS project itself, which opens against the relative path to the GeoPackage so that anyone who clones the repository can reproduce the map.
