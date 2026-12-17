# MapStats

**Zonal statistics, boxplots and exploratory data analysis in QGIS**

Compare raster bands and point attributes inside polygons. Click an outlier to locate it on the map, check whether a mapped area contains distinct groups, or examine how values change across a boundary.

[English guide](geo_zonal/README.md) · [Guia em português](geo_zonal/README.pt-BR.md) · [Development and tests](DEVELOPMENT.md) · [Changes](CHANGELOG.md)

## Try it

1. In QGIS, select **Plugins → Manage and Install Plugins → Install from ZIP** and choose the MapStats installer. If you have the source tree, run `python package.py` to build it first.
2. Open MapStats, choose a polygon layer and check one or more raster bands or numeric point fields. You can also draw a temporary area.
3. Click **Calculate statistics**. Open **Statistics and boxplots** and click a reading to see its location.
4. In **Analyses**, choose **Heterogeneity** and click **Run**. Double-click an area in the table to investigate possible groups with the same channels.

For a reproducible example, use the synthetic project described in the [guide](geo_zonal/README.md). The example generator creates 3,000 readings, three units and seven saved analyses.

## Requirements

QGIS 3.44 or 4.x with NumPy and GDAL/OGR. Matplotlib is needed for Analyses, SciPy for selected methods and IDW, Shapely 2 or later for boundaries, and openpyxl for Excel workbooks. MapStats uses the Python environment supplied with QGIS.

English is the default. To switch, open **Project → Language → Português (Brasil)** and restart QGIS. MapStats leaves the language of QGIS unchanged.

## Cite and reuse

Ivan Pereira Marques. *MapStats*, version 0.6.0. Software for QGIS. See [CITATION.cff](CITATION.cff).

Copyright © 2026 Ivan Pereira Marques. Licensed under the GNU General Public License, version 3 only ([GPL-3.0-only](LICENSE)).
