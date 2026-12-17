"""Keep practical interpretation separate from calculation details."""
from .i18n import translate as _t
from html import escape
from qgis.PyQt.QtWidgets import QDialog,QVBoxLayout,QTextBrowser,QTabWidget,QLabel,QWidget
from .widgets import button,row

CORRELATIONS={
    "Pearson":_t("Use for a straight-line trend. Extreme values can have a large effect."),
    "Spearman":_t("Compares ranks. Use for a consistent rise or fall, even along a curve."),
    "Kendall":_t("Compares two locations at a time. Use to see whether the channels agree on which location has the higher value.")
}

def correlation_hint(name):
    return CORRELATIONS.get(name,"")

def explanation(question,meaning,example,caution):
    return question,meaning+_t("\n\nExample · ")+example+_t("\n\nWhat to check · ")+caution


QUESTIONS=[
    explanation(_t("Where do most values fall?"),
        _t("The horizontal axis divides values into ranges. Bar height shows how many readings fall in each range."),
        _t("A bar reaching 80 for the range 10 to 15 represents 80 readings. Two tall bars separated by a low stretch can suggest two concentrations."),
        _t("Change the number of bins. If both peaks persist, select each one to see where its readings occur on the map.")),
    explanation(_t("When one value rises, what happens to the other?"),
        _t("Each point pairs two measurements at the same location. Read the first on the horizontal axis and the second on the vertical axis."),
        _t("An upward slope from left to right means both channels tend to rise together. A downward slope means one usually falls as the other rises."),
        _t("Look for curves and separate groups. A single coefficient can hide these patterns. Drag over a group to locate its points on the map.")),
    explanation(_t("Which area most resembles the reference?"),
        _t("The ranking compares low, central and high values in each channel. The reference scores 100. Other areas follow in order of similarity."),
        _t("An area scoring 82 has a closer profile to the reference than one scoring 60. A score of 82 does not imply an 82% spatial overlap."),
        _t("Check Minimum N in the table. It is the smallest number of readings among the channels for that area. Small samples can make comparisons unstable.")),
    explanation(_t("Which areas have similar profiles?"),
        _t("Each row and column represents an area. Their intersection shows how similar the channel distributions are. The diagonal is 100 because each area is compared with itself."),
        _t("If A and B score 90 and A and C score 45, A has a profile closer to B."),
        _t("Compare values within the same matrix. To see whether two variables rise together within one area, use Correlation matrix.")),
    explanation(_t("How can I identify sets of similar areas?"),
        _t("Each branch starts with an area. The tree joins the most similar profiles first. Follow two branches until they meet and read the distance on the horizontal axis."),
        _t("If A and B join at 0.3 and C joins them at 1.2, A and B are the closest pair of the three."),
        _t("Check the distance at the join. Two adjacent rows can belong to branches that only meet much farther along the axis.")),
    explanation(_t("How can I divide readings into groups?"),
        _t("In Subpopulations, choose how many groups to test. K-means groups readings with similar values across the selected channels. It ignores map position."),
        _t("With two groups, bars at 65% and 35% show the share of readings in each group. The table shows which channels have different means."),
        _t("Even a continuous distribution can be split in two. Use Likely groups to check whether one group is enough and Create layer to see where the groups occur.")),
    (_t("What changes across or along the boundary?"),
     _t("""Cross section · Shows the central value in each band. Zero marks the boundary. The left side is outside and the right side is inside.

Heatmap · Set segment length to see where change is concentrated. A strong difference along a short segment can disappear in the overall profile.

Contrast map · Compares the two sides of each segment. If the inside median is 12 and the outside median is 8, contrast is +4. Red means higher inside, blue means higher outside, and gray indicates insufficient data.""")),
    explanation(_t("How can I view several channels on two axes?"),
        _t("Principal component analysis (PCA) combines channels to summarize differences between points. The first axis captures as much variation as possible. The second captures part of what remains."),
        _t("If PC1 explains 60% and PC2 explains 25%, the plot represents 85% of the variation. Nearby points may still differ in the remaining 15%."),
        _t("Check which channels have the largest weights on each axis. If the cumulative percentage is low, treat apparent separations with caution.")),
    explanation(_t("Do the values suggest one group or several?"),
        _t("Imagine the readings as points forming one or more overlapping clouds. A Gaussian mixture model (GMM) tests how many clouds help explain the data. The lowest BIC identifies the preferred model among those tested."),
        _t("A point with 98% probability for one group and 2% for the other fits the first much better. At 51% and 49%, it is almost a tie. A black circle marks points whose highest probability falls below 70%."),
        _t("Use Create groups to map them. Check whether repeated values or gaps in coverage explain a concentration.")),
    explanation(_t("Where are readings concentrated?"),
        _t("A histogram counts readings in ranges. Kernel density estimation (KDE) draws a smooth curve for one channel or a density map for two. Peaks mark frequent values."),
        _t("Two peaks with a valley between them suggest two concentrations. Peak height measures density rather than a count of readings."),
        _t("Vary the smoothing. Very low values reveal small fluctuations and very high values can merge peaks. See which concentrations persist.")),
    explanation(_t("How many groups are most clearly separated?"),
        _t("Silhouette compares how close each point is to its own group and to the nearest other group. Near 1, groups are well separated. Near zero, they overlap. Negative scores suggest a point is closer to another group."),
        _t("If the average is 0.70 for two groups and 0.32 for three, two groups give clearer separation."),
        _t("The tallest bar compares only the options tested. To assess whether a single group is enough, use Likely groups.")),
    explanation(_t("Which channels make this area stand out?"),
        _t("Each line represents an area. Orange highlights the reference. To compare channels on different scales, the plot shows how far each area’s median lies from the average median."),
        _t("If the line lies above zero in the first channel and below zero in the second, the area has relatively high values in the first and low values in the second."),
        _t("Zero is the mean of the area medians for each channel. See the table for values in original units. Changing the set of areas can shift this mean.")),
    explanation(_t("Which channel best distinguishes the two areas?"),
        _t("Compare a reading from A with one from B. AUC measures how consistently the higher value comes from the same area. At 0.5, neither leads. At 1, all values in one area exceed all values in the other."),
        _t("An AUC of 0.90 means about 9 out of 10 pairs follow the same order. Ties count half. The table shows which area tends to have the higher value."),
        _t("AUC is distinct from classification accuracy. Two areas can have the same median and different spreads. Also check overlap in the table.")),
    (_t("How do channels vary together within one area?"),
     _t("""Find the intersection of one channel’s row and another’s column. Near +1, the channels tend to increase together. Near −1, one increases as the other decreases.

Pearson · Use when points follow a straight line. An extreme value can strongly affect the result.

Spearman · Compares ranks. Use when one channel rises with another, even if the rise gradually slows.

Kendall · Takes two locations at a time and checks whether the channels agree on which has the higher value. It accounts for ties.

What to check · A value near zero can hide a U-shaped curve. Open Scatter plot to see the shape of the relationship.""")),
    explanation(_t("How much does each channel influence grouping?"),
        _t("MapStats groups the readings using all channels. It then removes one channel at a time and repeats the grouping with the same locations and group count."),
        _t("If removing X changes the group for 30% of readings and removing Y changes it for 2%, grouping depends more on X in this test."),
        _t("A short bar may mean another channel carries similar information. Check the Correlation matrix before dropping a variable.")),
    explanation(_t("Which areas vary most internally?"),
        _t("Long bars mean a wider spread in the middle half of the values. The ranking uses this spread. The table adds clues such as peaks and groups of nearby points."),
        _t("If 85% of neighbors belong to the same group and 50% would be expected by chance, the groups may form patches on the map."),
        _t("A gradual change can also produce a long bar. Double-click a table row and click Run to compare one and two clusters with the same channels."))
]

def help_sections(layout,question,answer,details):
    tabs=QTabWidget()
    for label,heading,body in ((_t("How to interpret"),question,answer),(_t("Calculation details"),"",details)):
        page=QTextBrowser()
        if heading:
            blocks=[]
            for part in body.split("\n\n"):
                term,sep,detail=part.partition(" · ")
                line=("<b>"+escape(term)+"</b> · "+escape(detail)) if sep else escape(part)
                blocks.append('<p style="margin-top:0;margin-bottom:9px">'+line+'</p>')
            page.setHtml("".join(blocks))
        else:
            page.setPlainText(body)
        page.document().setDocumentMargin(10)
        if heading:
            wrap=QWidget()
            inner=QVBoxLayout(wrap)
            inner.setContentsMargins(8,9,8,8)
            title=QLabel(heading)
            title.setWordWrap(True)
            font=title.font()
            font.setBold(True)
            title.setFont(font)
            inner.addWidget(title)
            inner.addWidget(page)
            tabs.addTab(wrap,label)
        else:
            tabs.addTab(page,label)
    layout.addWidget(tabs)

HELP=_t("""Which adjustment should I use before dividing?

Start with No adjustment. Consider a band with three readings, −0.20 / 0.50 / 2.00, and a target of 0.01.

No adjustment
Keeps −0.20 / 0.50 / 2.00. Calculations use the original measurements. Division by zero gives a missing result.

Additive shift
Add 0.21 to the entire band to obtain 0.01 / 0.71 / 2.21. Differences stay the same, but ratios change. The minimum is calculated separately for each band over the entire layer, ignoring NoData. If it already meets or exceeds the target, nothing changes. A single extreme negative value can shift every reading. Check the minimum and shift in the results.

Floor
Gives 0.01 / 0.50 / 2.00. Only values below the floor are replaced. This avoids very small denominators but can introduce many repeated values and artificially high ratios.

Mask
Gives missing / 0.50 / 2.00. Values below the threshold are discarded. Use a known physical limit for the measurement and check where coverage was lost.

Add a constant
Adding 0.01 gives −0.19 / 0.51 / 2.01. Use a known correction. Negative values may remain.

Letters and division threshold
A, B and the other letters are the inputs you selected. Leave Letters blank to adjust all inputs. Enter B to adjust only the denominator in A / B or AB to adjust both A and B. Adjustments apply only to this expression. The division threshold acts on the entire divisor after adjustment. With a threshold of 0.01, divisors from −0.01 to +0.01 inclusive produce missing values. To keep a shifted minimum of 0.01, set the division threshold to zero.

Choosing a method
If division is unstable near zero, first try a threshold on the original channel. Compare how many readings are lost and where. Choose a tolerance in the appropriate units. A value of 0.01% K has a different physical meaning from 0.01 ppm eTh.

What do the templates measure?
• eU/eTh compares equivalent uranium with equivalent thorium. With both in ppm the ratio is dimensionless. High values may reflect high eU or very low eTh.
• eTh/K and eU/K compare each channel with potassium. Check whether K is a percentage or a fraction.
• The F parameter combines K × eU / eTh. Check all three channels before interpreting an anomaly.
• NDVI uses the contrast between near infrared and red for vegetation. This NDWI uses green and near infrared to highlight surface water. NDMI uses shortwave infrared to assess moisture. NBR helps detect burn effects. SAVI includes a soil adjustment term.
• For optical data, apply the product scale and offset exactly once. MapStats uses values read by QGIS. Avoid shifting by the scene minimum. With near infrared at 0.40 and red at 0.20, NDVI is 0.333. Adding 0.01 to both bands lowers it to 0.323.

Custom expressions
Use decimal points in formulas. A ^ 2 squares A, sqrt(A) takes the square root, and abs(A) gives the distance from zero. ln and log10 are natural and base-10 logarithms. exp reverses the natural logarithm. Operations without real results are discarded.""")

def show_help(parent):
    dlg=QDialog(parent)
    dlg.setWindowTitle(_t("MapStats · Indices and adjustments"))
    dlg.resize(650,525)
    lay=QVBoxLayout(dlg)
    view=QTextBrowser()
    view.setPlainText(HELP)
    lay.addWidget(view)
    row(lay,None,button(_t("Close"),dlg.accept))
    dlg.exec()

