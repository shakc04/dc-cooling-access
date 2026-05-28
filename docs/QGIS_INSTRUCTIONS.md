# Building the QGIS project and print layout

The Python pipeline produces one file, `data/processed/dc_cooling_access.gpkg`,
that holds every layer already projected to EPSG:26985 and already carrying the
computed fields. Your job in QGIS is to style those layers and compose the print
layout that becomes the portfolio image. None of this requires re-running any
analysis; you are working entirely from the GeoPackage.

Each step carries a short note on why it is done that way, since the reasoning
behind the projection and the styling choices is the part worth holding on to.

## 1. Project setup

1. Open QGIS, start a new project, and save it immediately as `dc_cooling_access.qgz` in the repository root.
2. Set the project CRS to **EPSG:26985** (Project > Properties > CRS). Why: this is NAD83 Maryland State Plane in meters, the system the District uses, and the correct choice for measuring walking distances and tract areas. Distance work done in degrees (EPSG:4326) is wrong, and being able to say why is half the point of the project.
3. Add a basemap. Web > QuickMapServices > OSM Standard is fine, or the CartoDB Positron light basemap, which reads better under a choropleth. If QuickMapServices is not installed, get it from Plugins > Manage and Install Plugins.

## 2. Load the layers

Layer > Add Layer > Add Vector Layer, point at `dc_cooling_access.gpkg`, and add these layers. Order them top to bottom in the panel as listed:

- `cooling_centers`
- `priority_gaps`
- `walk_served_area`
- `tracts`

You can leave `walk_isochrones` and `buffer_served_area` out of the final map; they exist for the methodology figure and the buffer-versus-network comparison.

## 3. Styling

### tracts, as the bivariate gap layer

This is the centerpiece. The field `biv_class` holds a value from 1 to 9 that crosses access into vulnerability, and the color for each value is fixed, so use a categorized renderer with these exact colors:

| biv_class | meaning                                   | hex       |
|-----------|-------------------------------------------|-----------|
| 1         | most access, least vulnerable             | `#e8e8e8` |
| 2         |                                           | `#ace4e4` |
| 3         |                                           | `#5ac8c8` |
| 4         |                                           | `#dfb0d6` |
| 5         |                                           | `#a5add3` |
| 6         |                                           | `#5698b9` |
| 7         | least access, most vulnerable (the gap)   | `#be64ac` |
| 8         |                                           | `#8c62aa` |
| 9         | most access, most vulnerable              | `#3b4994` |

Symbology tab > Categorized > Value `biv_class` > Classify, then double-click each class and set the hex. Set the polygon stroke to white at 0.2 mm so tract edges read without dominating. The magenta class 7 is the alert corner, the tracts that are both least served and most vulnerable.

Build the bivariate legend as a separate graphic. QGIS does not draw a 3x3 bivariate key natively, so use the 3x3 color swatch image the pipeline writes to `layout/preview_bivariate.png` as your reference, and recreate the small 3x3 grid in the print layout with the same nine colors, labeling the x axis "more access" and the y axis "more vulnerable".

### walk_served_area

A single semi-transparent fill, `#5ac8c8` at about 35 percent opacity, no stroke, so the served footprint reads as a wash over the basemap. This sits above `tracts` only if you make a separate access map; for the bivariate map you can hide it.

### cooling_centers

Simple marker, a dark circle around 2.5 mm, white stroke 0.4 mm, so the centers stand out over any fill. Label them with the center name only if the map is not too crowded; for the citywide view, leave them unlabeled and note the count in the layout text.

### priority_gaps

A heavy outline only, no fill, in a dark red around `#a50f15` at 0.6 mm, so the gap tracts are ringed on top of the bivariate fill and the eye goes straight to them.

## 4. The print layout

Project > New Print Layout, name it "DC cooling access gap".

1. Add the map frame (Add Item > Add Map), set it to the DC extent, and lock layers so later panel changes do not disturb it.
2. Add a title, plain and specific, for example "Cooling-center access and heat vulnerability, Washington DC".
3. Add the bivariate 3x3 legend you built, plus a normal QGIS legend for the cooling centers and the priority-gap outline.
4. Add a scale bar in metric units and a north arrow.
5. Add a text box with the data sources and the date, and one line on method: "15-minute pedestrian network reach; tract population apportioned to building footprints; vulnerability is the mean of standardized over-65 share, poverty rate, and inverse canopy."
6. Add a short credit line with your name.

Export with Layout > Export as Image, PNG, 300 dpi, into `layout/dc_cooling_access_gap.png`.

## 5. Optional second panel: method comparison

A second small map or inset can put `buffer_served_area` beside `walk_served_area`, with one sentence reporting the difference in served population that the pipeline writes to `data/processed/summary.json`. The point of the panel is to show that the straight-line buffer counts more people as covered than the network walk does, which is why the network figure is the one reported in the findings.

## 6. Save

Save the `.qgz`. Confirm the layers point at the relative path `data/processed/dc_cooling_access.gpkg` so the project opens for anyone who clones the repository. Layer > Properties does not move the file; if you used an absolute path, remove and re-add the layer from inside the repository folder.
