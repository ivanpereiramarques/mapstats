# MapStats

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25317502.svg)](https://doi.org/10.5281/zenodo.25317502)

**Zonal statistics, boxplots and exploratory data analysis in QGIS**

Compare raster bands and point attributes inside polygons. Click an outlier to locate it on the map, check whether a mapped area contains distinct groups, or examine how values change across a boundary.

[English guide](geo_zonal/README.md) · [Guia em português](geo_zonal/README.pt-BR.md) · [Development and tests](DEVELOPMENT.md) · [Changes](CHANGELOG.md)

[**Download MapStats 0.6.1 for QGIS**](https://github.com/ivanpereiramarques/mapstats/releases/download/v0.6.1/MapStats-0.6.1.zip) · [Release notes](https://github.com/ivanpereiramarques/mapstats/releases/tag/v0.6.1)

## Watch MapStats in QGIS

[![Interactive boxplots alongside the geologic map of Castro, Paraná, Brazil](docs/mapstats.jpg)](https://github.com/ivanpereiramarques/mapstats/raw/refs/heads/main/docs/mapstats.mp4)

[Watch in English](https://github.com/ivanpereiramarques/mapstats/raw/refs/heads/main/docs/mapstats.mp4) · [Assistir em português](https://github.com/ivanpereiramarques/mapstats/raw/refs/heads/main/docs/mapstats.pt-BR.mp4) · 1 min 13 s

Explore four raster bands across geologic units near Castro, Brazil. Locate an outlier, find areas with similar values, then narrow a scatter plot selection from 47,992 readings to 65 and see the result on the map.

## Try it

1. In QGIS, select **Plugins → Manage and Install Plugins → Install from ZIP** and choose the MapStats installer. If you have the source tree, run `python package.py` to build it first.
2. Open MapStats, choose a polygon layer and check one or more raster bands or numeric point fields. You can also draw a temporary area.
3. Click **Calculate statistics**. Open **Statistics and boxplots** and click a reading to see its location.
4. In **Analyses**, choose **Heterogeneity** and click **Run**. Double-click an area in the table to investigate possible groups with the same channels.

Download the [example project](https://github.com/ivanpereiramarques/mapstats/releases/download/v0.6.1/MapStats_Example_0.6.1.qgz) and the [standalone report](https://github.com/ivanpereiramarques/mapstats/releases/download/v0.6.1/MapStats_Report_0.6.1.html). The project contains 3,000 synthetic readings, three units and seven saved analyses. The [guide](geo_zonal/README.md) explains how to reproduce it. The Castro data shown in the video are separate from this example.

## Requirements

QGIS 3.44 or 4.x with NumPy and GDAL/OGR. Matplotlib is needed for Analyses, SciPy for selected methods and IDW, Shapely 2 or later for boundaries, and openpyxl for Excel workbooks. MapStats uses the Python environment supplied with QGIS.

English is the default. To switch, open **Project → Language → Português (Brasil)** and restart QGIS. MapStats leaves the language of QGIS unchanged.

## Cite and reuse

Pereira Marques, I. (2026). *MapStats* (Version v0.6.1) [Computer software]. Zenodo. [https://doi.org/10.5281/zenodo.25317945](https://doi.org/10.5281/zenodo.25317945)

Use the version DOI above to cite this release. To refer to the project across all versions, use [10.5281/zenodo.25317502](https://doi.org/10.5281/zenodo.25317502). See [CITATION.cff](CITATION.cff) for citation metadata or [Zenodo](https://doi.org/10.5281/zenodo.25317503) for version 0.6.0.

Copyright © 2026 Ivan Pereira Marques. Licensed under the GNU General Public License, version 3 only ([GPL-3.0-only](LICENSE)).
