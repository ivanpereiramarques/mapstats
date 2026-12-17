"""Panel and report text in the method order stored in projects."""
from .i18n import translate as _t
NAMES=[_t("Histogram"),_t("Scatter plot"),_t("Unit ranking"),_t("Similarity matrix"),
       _t("Dendrogram"),_t("Subpopulations"),_t("Boundaries"),"PCA",_t("Likely groups (GMM)"),
       _t("Kernel density (KDE)"),_t("Silhouette"),_t("Area profiles"),_t("Separation power"),
       _t("Correlation matrix"),_t("Sensitivity"),_t("Heterogeneity")]

BRIEF=[
    _t("Select bars to locate readings on the map."),
    _t("Each point pairs two readings at one location. Drag to select a group."),
    _t("Areas most similar to the reference appear first."),
    _t("Compare areas. Values closer to 100 mean more similar profiles."),
    _t("Branches that merge at shorter distances indicate more similar areas."),
    _t("Choose how many groups to test. Use Create layer to map them."),
    _t("Set the segment length to view the heatmap."),
    _t("The first two axes capture the most variation. Drag to select points."),
    _t("Color indicates the most likely group. Black circles indicate greater uncertainty."),
    _t("Use one channel for a curve or two to see where readings concentrate."),
    _t("The tallest bar marks the best separation among the tested groupings."),
    _t("The orange line highlights the reference. Zero is the mean of the medians for each channel."),
    _t("Closer to 1 means stronger separation. At 0.5, neither area tends to have the higher value."),
    _t("Compare channels at the same locations in the selected area."),
    _t("Longer bars mean more readings changed groups when the channel was removed."),
    _t("Longer bars indicate greater variation within the area.")
]

PROFILE=(_t("Each area has the same weight. The comparison uses five values per channel (P10, Q1, median, Q3 and P90) on a common scale. It skips constant channels and incomplete areas. The index is 100 / (1 + distance). Distance is the square root of the mean squared difference between standardized profiles."))

METHODS=[
    _t("Each bar counts readings in a bin. Values on its upper edge go into the next bin, except in the last bin. Automatic uses the Freedman–Diaconis rule or the square root of the count, with a limit of 80 bins."),
    _t("The table uses all pairs visible in both variables. The plot may show a sample. Pearson measures a linear relationship. The result is blank if either variable is constant."),
    PROFILE+_t("\n\nMinimum N is the smallest valid count across the channels of an area."),
    PROFILE+_t("\n\nThe diagonal is 100. Compare scores within the same set of areas and channels."),
    PROFILE+_t("\n\nThe tree merges the two groups with the lowest average distance between their members. The vertical order is for readability."),
    _t("K-means assigns each reading to the nearest group center, then updates the centers. It uses standardized channels, five starts and up to 50,000 readings for fitting. It classifies all complete readings. Location plays no role in grouping."),
    _t("""Negative distances fall outside the area and positive distances inside. Zero counts as inside. The shaded band spans the first to third quartiles. Each reading belongs to the nearest segment.

Contrast is the inside median minus the outside median. Red indicates higher values inside, blue indicates higher values outside, and gray indicates too few readings. Selecting a neighbor restricts the analysis to the shared boundary."""),
    _t("PCA standardizes channels before combining their values. The table lists the weights and percentage of variation explained by each axis. The plot displays up to 60,000 points. Selection uses all points."),
    _t("""The Gaussian mixture model (GMM) compares one group through the selected maximum. The Bayesian information criterion (BIC) penalizes extra groups. Lower scores indicate a better balance of fit and complexity.

Fitting uses up to 20,000 readings and all selected channels. The plot shows the first two channels or, for a single channel, the highest probability. A black circle marks probabilities below 70%. This visual cue leaves assignments unchanged. The output layer stores the probabilities."""),
    _t("Kernel density estimation (KDE) uses Gaussian curves. Smoothing multiplies Scott’s bandwidth. Height measures relative concentration. Use Histogram to count readings by range."),
    _t("The silhouette compares the average distance to points in the same group with the average distance to the nearest other group. It uses up to 2,000 standardized readings and needs at least two groups. Use Likely groups to test a single group."),
    _t("In each channel, MapStats subtracts the mean of the area medians from each median and divides by their standard deviation. Constant channels stay at zero. Complete areas have equal weight."),
    _t("""The area under the curve (AUC) uses the direction that best separates the areas. Ties count half.

AUC describes how consistently one area has higher values. Classification accuracy is a separate measure. Cohen’s d compares means. A positive value means A has the higher mean. Overlap measures how much the distributions coincide. Bhattacharyya distance increases as they diverge. Both use 32 common bins and depend on bin width."""),
    _t("""Pearson uses measured values. Spearman uses their ranks and gives tied values their mean rank. Kendall compares pairs and adjusts for ties (tau-b).

Red indicates channels that tend to increase together. Blue indicates opposite directions. Gray marks a constant channel. Only locations with all channels contribute. Correlation alone cannot establish cause and effect."""),
    _t("Every K-means test uses the same readings and number of groups. Group labels are aligned before changes are counted. The adjusted Rand index equals 1 for identical partitions and is close to zero for chance agreement."),
    _t("""The ranking compares the width of the central half of each channel (Q3 minus Q1) with the average width across areas. It requires at least 20 complete readings and at least 2 × (number of channels + 1).

Screening uses up to 2,500 locations to detect peaks, compare one and two clusters by BIC, and check the four nearest neighbors. A positive BIC 1 minus BIC 2 favors two groups. Screening does not affect the ranking.""")
]

SEARCH=_t("""Channel ranges · Set a minimum and maximum for each selected channel. All channels must pass.

Standardized Euclidean · Measures how far each channel lies from its mean, allowing for differences in scale.

Mahalanobis · Also accounts for channels that tend to vary together. Use it when the combination matters.

For both distances, smaller values mean a closer match.""")

SEARCH_DETAILS=_t("""P05 to P95 trims the extremes. Q1 to Q3 uses the middle half. Mean ± 1 SD uses one standard deviation on each side of the mean. Minimum to maximum includes the extremes.

Percentile cutoffs come from the reference. P95 is a percentile, not a confidence level. Choose Maximum value to enter a distance threshold.

Match measures the share of valid data that meet the criterion before size filters. It counts points or pixel area. The report includes the reference even when it is excluded from the search.""")

REVIEW=(_t("Hide affects the plot, histogram, scatter plot and KDE. Exclude removes the reading from calculations for this area and channel."))
