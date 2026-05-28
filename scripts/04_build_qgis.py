"""
Stage 4: assemble the QGIS project and export the print layout, headlessly.

This builds dc_cooling_access.qgz from the processed GeoPackage, applies the
styling described in docs/QGIS_INSTRUCTIONS.md, composes an A4 print layout with
the bivariate gap map, and exports it to layout/dc_cooling_access_gap.png. It is
the scripted equivalent of the click-by-click guide, kept so the cartographic
product can be regenerated without manual steps.

Run it with the Python that ships inside QGIS, for example on macOS:

    QGIS_PREFIX_PATH=/Applications/QGIS.app/Contents/MacOS \
    /Applications/QGIS.app/Contents/MacOS/bin/python3 scripts/04_build_qgis.py
"""

import os
from pathlib import Path

from qgis.core import (
    QgsApplication, QgsProject, QgsVectorLayer, QgsRasterLayer,
    QgsCoordinateReferenceSystem, QgsCategorizedSymbolRenderer,
    QgsRendererCategory, QgsFillSymbol, QgsMarkerSymbol,
    QgsPrintLayout, QgsLayoutItemMap, QgsLayoutItemLabel,
    QgsLayoutItemLegend, QgsLayoutItemPicture, QgsLayoutItemScaleBar,
    QgsLayoutPoint, QgsLayoutSize, QgsLayoutExporter, QgsRectangle,
    QgsUnitTypes, QgsLayerTreeGroup, QgsTextFormat,
)
from qgis.PyQt.QtGui import QFont, QColor
from qgis.PyQt.QtCore import QRectF

ROOT = Path(__file__).resolve().parent.parent
GPKG = ROOT / "data" / "processed" / "dc_cooling_access.gpkg"
LEGEND = ROOT / "layout" / "bivariate_legend.png"
QGZ = ROOT / "dc_cooling_access.qgz"
OUT_PNG = ROOT / "layout" / "dc_cooling_access_gap.png"

BIV = {1: "#e8e8e8", 2: "#ace4e4", 3: "#5ac8c8",
       4: "#dfb0d6", 5: "#a5add3", 6: "#5698b9",
       7: "#be64ac", 8: "#8c62aa", 9: "#3b4994"}
BIV_LABEL = {7: "least access, most vulnerable", 9: "most access, most vulnerable",
             1: "most access, least vulnerable"}


def gpkg_layer(name, title):
    lyr = QgsVectorLayer(f"{GPKG}|layername={name}", title, "ogr")
    if not lyr.isValid():
        raise SystemExit(f"layer {name} failed to load")
    return lyr


def style_tracts(lyr):
    cats = []
    for cls, hexcol in BIV.items():
        sym = QgsFillSymbol.createSimple({
            "color": hexcol, "outline_color": "white", "outline_width": "0.2"})
        cats.append(QgsRendererCategory(cls, sym, BIV_LABEL.get(cls, "")))
    lyr.setRenderer(QgsCategorizedSymbolRenderer("biv_class", cats))


def style_centers(lyr):
    sym = QgsMarkerSymbol.createSimple({
        "name": "circle", "color": "#222222",
        "outline_color": "white", "outline_width": "0.4", "size": "2.4"})
    lyr.renderer().setSymbol(sym)


def style_gaps(lyr):
    sym = QgsFillSymbol.createSimple({
        "color": "0,0,0,0", "style": "no",
        "outline_color": "#a50f15", "outline_width": "0.7"})
    lyr.renderer().setSymbol(sym)


def basemap():
    uri = ("type=xyz&url=https://basemaps.cartocdn.com/light_all/"
           "%7Bz%7D/%7Bx%7D/%7By%7D.png&zmax=20&zmin=0")
    return QgsRasterLayer(uri, "Positron basemap", "wms")


def build_layout(project, tracts, centers, gaps):
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName("DC cooling access gap")

    ext = tracts.extent()
    ext.scale(1.06)

    m = QgsLayoutItemMap(layout)
    m.attemptMove(QgsLayoutPoint(8, 20, QgsUnitTypes.LayoutMillimeters))
    m.attemptResize(QgsLayoutSize(194, 208, QgsUnitTypes.LayoutMillimeters))
    m.setCrs(QgsCoordinateReferenceSystem("EPSG:26985"))
    m.setExtent(ext)
    m.setBackgroundColor(QColor("white"))
    layout.addLayoutItem(m)

    title = QgsLayoutItemLabel(layout)
    title.setText("Cooling-center access and heat vulnerability, Washington DC")
    f = QFont("Helvetica", 16); f.setBold(True)
    title.setFont(f)
    title.attemptMove(QgsLayoutPoint(8, 8, QgsUnitTypes.LayoutMillimeters))
    title.attemptResize(QgsLayoutSize(194, 10, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(title)

    if LEGEND.exists():
        pic = QgsLayoutItemPicture(layout)
        pic.setPicturePath(str(LEGEND))
        pic.attemptMove(QgsLayoutPoint(10, 232, QgsUnitTypes.LayoutMillimeters))
        pic.attemptResize(QgsLayoutSize(42, 42, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(pic)

    leg = QgsLayoutItemLegend(layout)
    leg.setTitle("")
    leg.setLinkedMap(m)
    leg.setLegendFilterByMapEnabled(False)
    leg.setAutoUpdateModel(False)
    grp = leg.model().rootGroup()
    grp.clear()
    grp.addLayer(centers)
    grp.addLayer(gaps)
    leg.attemptMove(QgsLayoutPoint(60, 234, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(leg)

    sb = QgsLayoutItemScaleBar(layout)
    sb.setStyle("Single Box")
    sb.setLinkedMap(m)
    sb.setUnits(QgsUnitTypes.DistanceKilometers)
    sb.setUnitLabel("km")
    sb.setNumberOfSegments(2)
    sb.setNumberOfSegmentsLeft(0)
    sb.setUnitsPerSegment(2)
    sb.attemptMove(QgsLayoutPoint(135, 258, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(sb)

    note = QgsLayoutItemLabel(layout)
    note.setText(
        "Sources: Open Data DC (cooling centers, tree canopy 2020), "
        "OpenStreetMap (pedestrian network, building footprints), "
        "US Census ACS 2023 5-year. Method: 15-minute pedestrian network "
        "reach; tract population apportioned to building footprints; "
        "vulnerability is the mean of standardized over-65 share, poverty "
        "rate, and inverse tree canopy.\nSakthi Chandramohan")
    nf = QFont("Helvetica", 7)
    note.setFont(nf)
    note.attemptMove(QgsLayoutPoint(8, 278, QgsUnitTypes.LayoutMillimeters))
    note.attemptResize(QgsLayoutSize(194, 16, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(note)

    project.layoutManager().addLayout(layout)
    return layout


def main():
    prefix = os.environ.get("QGIS_PREFIX_PATH",
                            "/Applications/QGIS.app/Contents/MacOS")
    QgsApplication.setPrefixPath(prefix, True)
    app = QgsApplication([], False)
    app.initQgis()

    project = QgsProject.instance()
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:26985"))

    base = basemap()
    tracts = gpkg_layer("tracts", "Tracts (access x vulnerability)")
    centers = gpkg_layer("cooling_centers", "Cooling centers")
    gaps = gpkg_layer("priority_gaps", "Priority gap tracts")

    style_tracts(tracts)
    style_centers(centers)
    style_gaps(gaps)

    for lyr in (base, tracts, gaps, centers):
        project.addMapLayer(lyr)
    # draw order: basemap at bottom, then tracts, gaps outline, centers on top
    root = project.layerTreeRoot()
    order = [centers, gaps, tracts, base]
    root.setHasCustomLayerOrder(True)
    root.setCustomLayerOrder(order)

    layout = build_layout(project, tracts, centers, gaps)

    project.write(str(QGZ))
    print(f"wrote {QGZ.name}")

    exporter = QgsLayoutExporter(layout)
    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 300
    res = exporter.exportToImage(str(OUT_PNG), settings)
    print("export result code:", res, "->", OUT_PNG.name)

    app.exitQgis()


if __name__ == "__main__":
    main()
