# MapStats 0.6.1

**Zonal statistics, boxplots and exploratory data analysis for QGIS**

[Guia em português](README.pt-BR.md) · [Project page and video](https://ivanpereiramarques.github.io/#mapstats)

Start with a polygon, a map unit or a temporary sketch. Compare measured values across areas, inspect individual readings on the map and check whether differences occur throughout an area or along part of a boundary. MapStats reads layers in the current project. Source geometries and field values stay unchanged.

## Install and choose a language

Install MapStats from the [official QGIS Plugin Repository](https://plugins.qgis.org/plugins/geo_zonal/). In QGIS 3.44 or 4.x, open **Plugins → Manage and Install Plugins**. Under **All**, search for **MapStats** and click **Install Plugin**. Open the panel from the Plugins menu or the three-boxplot toolbar icon.

For manual installation, download [MapStats-0.6.1.zip](https://github.com/ivanpereiramarques/mapstats/releases/download/v0.6.1/MapStats-0.6.1.zip) and select **Install from ZIP** in the plugin manager. Choose the ZIP file without extracting it.

The plugin starts in English. To switch to Brazilian Portuguese, use **Project → Language → Português (Brasil)** in the panel and restart QGIS. To switch back, use **Projeto → Idioma → English**. This preference belongs to the plugin in the current profile. QGIS menus, system file dialogs, layer names, field values and saved entry names keep their own language.

Installing MapStats updates GeoZonal in the same plugin directory. Existing settings and project entries retain their original storage identifiers. Open older projects in the same QGIS major version that saved them, or a later version. Back up your project before upgrading QGIS. A saved report is a snapshot. Restore the entry and export the current report to regenerate plots and notes in another language.

## Start with your data

1. On **Data**, choose a polygon layer. **Selected only** limits the calculation to the polygons currently selected on the map. Alternatively, check the channels and click **Draw area**. Left-click to add vertices, right-click to finish and calculate, press Backspace to remove a vertex or Esc to cancel. Export results before clearing the temporary area.
2. Choose **By polygon** for individual features. The optional label includes the feature ID. Choose **By map unit** to dissolve polygons with the same field value before sampling. Fill empty group labels and fix invalid geometries first.
3. Select raster bands or numeric point fields. Double-click the unit column to add a label. A unit label does not convert the measurements. Text filters only change visibility. Previously checked items remain checked.
4. Click **Calculate statistics**. Use **Refresh layers** after adding layers. Recalculate after changing sources, formulas or coordinate reference systems.
5. Open **Statistics and boxplots**. Click an outlier to locate its reading. Click again to cycle through nearby candidates. Right-click for review actions.

### Quick selection

**Quick select** adds channels by name. Gamma-ray spectrometry, magnetometry and spectral indices use common field and band names. Landsat 8/9, Sentinel-2 and ASTER matching depends on sensor and physical band identifiers. A generic band number in a stack may refer to a different channel. Review the matches, filter by layer or choose **Select all visible**. Presets save layer and variable names in the current QGIS profile. Save a project entry to preserve formulas too.

## Reproduce the synthetic example

Open **MapStats_Example_0.6.1.qgz** with MapStats enabled. The project embeds three polygons and 3,000 synthetic readings on a 100 m grid. The coordinates and measurements are fictional. **Project → Restore from project** lists seven named examples. Start with **01 · Which unit should I investigate?**, then **02 · Two groups in granite**.

To reproduce the analysis manually, follow these steps.

1. Choose **Synthetic units → By map unit** and the field **unit**. Select K, eTh, eU and Edge from **Synthetic readings · 100 m grid**.
2. Open **Calculator** and select **eU / eTh**. Assign eU to A and eTh to B. Click **Apply**, calculate statistics and look for U_Th.
3. In **Analyses → Likely groups (GMM)**, choose Granite and use only K, eTh and eU. Run with up to five components. The best BIC in the example gives two groups of 451 and 466 readings out of 917. **Create groups** maps their probabilities.
4. Compare the separation with PCA, kernel density and silhouette. Drag a rectangle in the PCA plot to locate a group. Check for coverage gaps, repeated values, acquisition effects and gradual trends before interpreting a cluster as a distinct unit.
5. Open **Boundaries**. Choose Granite and Edge, 100 m width, five bands per side, 500 m segments and a minimum of one observation. The full perimeter gives 23 segments. Selecting Gneiss gives 12 and Quartzite gives 11.
6. Select a heatmap column and switch to **Cross section** to review that segment. The synthetic signal rises on both sides of part of the boundary. This can produce a strong near-edge response even when the difference between sides is small. **Create lines** makes a temporary result layer.

The companion **MapStats_Report_0.6.1.html** contains seven analyses and opens offline.

## Read the statistics and review outliers

Every valid point or cell center carries equal weight. A location on a shared boundary may contribute to more than one area. The number of observations can exceed the number of independent samples, especially with densely spaced data. Each source keeps its native sampling grid for single-variable statistics.

The box spans the first and third quartiles. Its central line is the median. The interquartile range (IQR) is Q3 minus Q1. Whiskers extend to the most extreme observed values within 1.5 IQR of either box edge. Values beyond the whiskers remain in the data by default. Percentiles use linear interpolation at position (N − 1) × p. SD uses the population divisor N. MAD is the median absolute deviation from the median without a scale factor.

- **Minimum**, **Maximum**, **Lower** and **Higher** locate readings and skip excluded values. Lower and Higher also skip ties. **Locate** centers the map on the point or raster cell center.
- **Hide from plot** removes the reading from the plotted distribution, histogram, scatter plot and KDE. Summary statistics and the automatic reference keep it.
- **Exclude from analysis** removes it from the calculation, plot and automatic reference for the current area and variable. Other areas and previously calculated variables retain their own reviews. **Restore reading** and **Undo** reverse review decisions.
- **Colors and layout** controls channel order, visibility and labels, palette, line weight, fill and orientation. Use **Vertical** to rotate a view. Excel charts use vertical boxes.
- The panel checks that QGIS has allocated space for it. A visible floating position is preserved. In small windows each tab can scroll.

## Indices, ratios and adjustments

A calculated channel evaluates an expression at each point or pixel before aggregation. A ratio of channel means can differ from the mean of pointwise ratios. Use fields from the same point layer, or raster bands sampled by nearest neighbor on the coarsest input grid. Check spatial registration and resolution. Missing and nonfinite inputs, undefined operations and rejected divisors give missing results.

Use A through H, decimal points, parentheses, +, −, *, /, ^, abs, sqrt, ln, log10 and exp. Templates cover common ratios, the F parameter, NDVI, NDWI, NDMI, NBR and SAVI. Check band identities and apply optical product scale and offset exactly once. Shifting reflectance by a scene minimum can distort a normalized index.

The default is **No adjustment**. To adjust only the denominator of A / B, enter B under **Letters**. Leave it blank to process each input independently. Consider an input of −0.20, 0.50 and 2.00 with a target or constant of 0.01.

| Adjustment | Result | Interpretation |
|---|---|---|
| No adjustment | −0.20, 0.50, 2.00 | Keeps original values. |
| Additive shift | 0.01, 0.71, 2.21 | Adds 0.21 throughout the band. The valid global minimum controls the shift. A single extreme can affect the entire band. |
| Floor | 0.01, 0.50, 2.00 | Replaces values below the floor. Many readings may become identical. |
| Mask | missing, 0.50, 2.00 | Discards readings below the threshold. Check coverage. |
| Add a constant | −0.19, 0.51, 2.01 | Applies a known correction. Negative values may remain. |

The division threshold acts on the absolute value of the full divisor after adjustments. With a threshold of 0.01, both −0.01 and +0.01 are rejected. Leave the threshold at zero to keep a shifted minimum of 0.01. Review the recorded minimum and offset for each input. Recalculate after editing formulas.

## Find similar areas

Choose the reference and source in **Similar areas**. Double-click a channel range to edit it. Reference readings must cover all selected variables for the distance methods.

- **Channel ranges** accepts a location when every selected variable falls within its limits. Use P05 to P95 to trim tails, Q1 to Q3 for the central half, Mean ± 1 SD for a symmetric interval or Minimum to maximum for the full range.
- **Standardized Euclidean** accounts for different channel scales. **Mahalanobis** also accounts for channels that move together. Lower distances indicate closer matches. A P95 cutoff comes from the reference distribution and carries no 95% confidence guarantee.
- **Raster searches** use the shared extent of the input grids. The reference grid sets the origin and CRS. Check nearest neighbor, bilinear, area-weighted average or required alignment. A minimum cell count removes small patches.
- **Point searches** use fields from one layer. Link distance controls the maximum gap between neighbors. A target outline extends half that distance around each observation. Require several lines if adjacent tracks should support a target. Cell weighting equalizes total weight per occupied cell during distance fitting. Optional IDW uses up to eight neighbors inside the link radius.
- **Match (%)** reports the fraction of valid readings or valid pixel area meeting the criteria before patch size or line filters. The table includes the reference even when **Exclude reference** is checked. A blank entry indicates no valid coverage. Overlapping areas can share observations.

Save temporary point, polygon, line and raster outputs to persistent files before closing the project.

## Choose an analysis

Select an area and channels in **Analyses**, then click **Run**. **How to interpret** includes examples and checks. **Calculation details** explains the method. For joint analyses, point readings are matched by feature and position. Rasters use nearest-neighbor sampling on the coarsest common grid. Complete readings are required. A sampled preview can omit points that are still included in a selection.

| Analysis | Question |
|---|---|
| Histogram | Where do most values fall? |
| Scatter plot | When one value rises, what happens to the other? |
| Unit ranking | Which area most resembles the reference? |
| Similarity matrix | Which areas have similar profiles? |
| Dendrogram | How can I identify sets of similar areas? |
| Subpopulations | How can I divide readings into groups? |
| Boundaries | What changes across or along the boundary? |
| PCA | How can I view several channels on two axes? |
| Likely groups (GMM) | Do the values suggest one group or several? |
| Kernel density (KDE) | Where are readings concentrated? |
| Silhouette | How many groups are most clearly separated? |
| Area profiles | Which channels make this area stand out? |
| Separation power | Which channel best distinguishes the two areas? |
| Correlation matrix | How do channels vary together within one area? |
| Sensitivity | How much does each channel influence grouping? |
| Heterogeneity | Which areas vary most internally? |

### Histogram

Each bar counts readings in a bin. Values on its upper edge go into the next bin, except in the last bin. Automatic uses the Freedman–Diaconis rule or the square root of the count, with a limit of 80 bins.

### Scatter plot

The table uses all pairs visible in both variables. The plot may show a sample. Pearson measures a linear relationship. The result is blank if either variable is constant.

### Unit ranking

Each area has the same weight. The comparison uses five values per channel (P10, Q1, median, Q3 and P90) on a common scale. It skips constant channels and incomplete areas. The index is 100 / (1 + distance). Distance is the square root of the mean squared difference between standardized profiles.

Minimum N is the smallest valid count across the channels of an area.

### Similarity matrix

Each area has the same weight. The comparison uses five values per channel (P10, Q1, median, Q3 and P90) on a common scale. It skips constant channels and incomplete areas. The index is 100 / (1 + distance). Distance is the square root of the mean squared difference between standardized profiles.

The diagonal is 100. Compare scores within the same set of areas and channels.

### Dendrogram

Each area has the same weight. The comparison uses five values per channel (P10, Q1, median, Q3 and P90) on a common scale. It skips constant channels and incomplete areas. The index is 100 / (1 + distance). Distance is the square root of the mean squared difference between standardized profiles.

The tree merges the two groups with the lowest average distance between their members. The vertical order is for readability.

### Subpopulations

K-means assigns each reading to the nearest group center, then updates the centers. It uses standardized channels, five starts and up to 50,000 readings for fitting. It classifies all complete readings. Location plays no role in grouping.

### Boundaries

Negative distances fall outside the area and positive distances inside. Zero counts as inside. The shaded band spans the first to third quartiles. Each reading belongs to the nearest segment.

Contrast is the inside median minus the outside median. Red indicates higher values inside, blue indicates higher values outside, and gray indicates too few readings. Selecting a neighbor restricts the analysis to the shared boundary.

### PCA

PCA standardizes channels before combining their values. The table lists the weights and percentage of variation explained by each axis. The plot displays up to 60,000 points. Selection uses all points.

### Likely groups (GMM)

The Gaussian mixture model (GMM) compares one group through the selected maximum. The Bayesian information criterion (BIC) penalizes extra groups. Lower scores indicate a better balance of fit and complexity.

Fitting uses up to 20,000 readings and all selected channels. The plot shows the first two channels or, for a single channel, the highest probability. A black circle marks probabilities below 70%. This visual cue leaves assignments unchanged. The output layer stores the probabilities.

### Kernel density (KDE)

Kernel density estimation (KDE) uses Gaussian curves. Smoothing multiplies Scott’s bandwidth. Height measures relative concentration. Use Histogram to count readings by range.

### Silhouette

The silhouette compares the average distance to points in the same group with the average distance to the nearest other group. It uses up to 2,000 standardized readings and needs at least two groups. Use Likely groups to test a single group.

### Area profiles

In each channel, MapStats subtracts the mean of the area medians from each median and divides by their standard deviation. Constant channels stay at zero. Complete areas have equal weight.

### Separation power

The area under the curve (AUC) uses the direction that best separates the areas. Ties count half.

AUC describes how consistently one area has higher values. Classification accuracy is a separate measure. Cohen’s d compares means. A positive value means A has the higher mean. Overlap measures how much the distributions coincide. Bhattacharyya distance increases as they diverge. Both use 32 common bins and depend on bin width.

### Correlation matrix

Pearson uses measured values. Spearman uses their ranks and gives tied values their mean rank. Kendall compares pairs and adjusts for ties (tau-b).

Red indicates channels that tend to increase together. Blue indicates opposite directions. Gray marks a constant channel. Only locations with all channels contribute. Correlation alone cannot establish cause and effect.

### Sensitivity

Every K-means test uses the same readings and number of groups. Group labels are aligned before changes are counted. The adjusted Rand index equals 1 for identical partitions and is close to zero for chance agreement.

### Heterogeneity

The ranking compares the width of the central half of each channel (Q3 minus Q1) with the average width across areas. It requires at least 20 complete readings and at least 2 × (number of channels + 1).

Screening uses up to 2,500 locations to detect peaks, compare one and two clusters by BIC, and check the four nearest neighbors. A positive BIC 1 minus BIC 2 favors two groups. Screening does not affect the ranking.

## Save, restore and export

Use **Project → Save settings to project** on the Data tab, or save a named analysis after calculation. Then save the QGIS project itself. Entries can include source names, formulas, coordinates, review decisions, figures and tables. Check what the project contains before sharing it.

**Restore from project** recalculates using the current layers. Keep layer IDs and field names stable. Reapply the same feature selection when required. Reviews are checked against feature or cell IDs, locations and values. For a saved similarity search, check the restored limits and map extent before running again. Map selections, temporary output layers and sketches require separate export.

- **CSV** includes full tables. Summary and reading exports use UTF-8 with a byte-order mark. English uses comma-separated fields and a decimal point. Portuguese uses semicolon-separated fields and a decimal comma. Reading exports include review state.
- **Excel** creates editable XY charts, tables and notes. Edit boxes in **Boxes** and outliers in **Plot data**. **Readings** is a snapshot. Changing its values will not recalculate the workbook. Use **Excel · tables only** or CSV for large exports.
- **PNG and SVG** follow the plot orientation. Choose a single boxplot to export the current area and variable.
- **HTML** exports the current result or saved snapshots, with embedded plots, method details and up to 3,000 rows per table. The file works offline.

## Requirements and license

QGIS 3.44 or 4.x, NumPy and GDAL/OGR. The Analyses tab uses Matplotlib. Profile comparisons, correlation, sensitivity, heterogeneity, KDE and optional IDW use SciPy. Boundary analysis requires Shapely 2 or later. Excel export uses openpyxl. Install missing components in the Python environment used by QGIS. MapStats does not install packages automatically.

MapStats is exploratory software. Validate interpretations against independent observations before making decisions.

Copyright © 2026 Ivan Pereira Marques · [GPL-3.0-only](LICENSE)
