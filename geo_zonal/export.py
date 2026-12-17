"""Summary workbooks and long-form CSV audit exports."""
from .i18n import translate as _t, DECIMAL, CSV_DELIMITER
import csv
import os
import tempfile
import re
import numpy as np
from .stats import COLUMNS, COLUMN_LABELS, STATES

KEY = [_t("Area"), _t("Variable"), _t("Unit"), _t("Source"), _t("CRS")]
SUMMARY = KEY + COLUMN_LABELS + [_t("Original valid N"), _t("NoData or nulls"), _t("Hidden"), _t("Excluded"), _t("Plot N")]
EXTREMES = KEY + [_t("Extreme"), _t("Value"), _t("Location"), "X", "Y", _t("Status")]
READINGS = KEY + [_t("Value"), _t("Location"), "X", "Y", _t("Status")]


def key(s):
    c = s.channel
    return [s.zone,c.name,c.unit,"Raster" if c.raster else _t("Points"),c.crs.authid() or c.crs.toWkt()]


def summary(s):
    return key(s)+[s.stats[k] for k in COLUMNS]+[len(s.v),s.missing,s.hidden,s.excluded,s.graph["N"]]


def readings(samples, reviewed=False):
    for s in samples:
        for i in (np.flatnonzero(s.state) if reviewed else range(len(s.v))):
            yield key(s)+s.record(i)+[STATES[s.state[i]]]


def extremes(samples):
    for s in samples:
        for high in (False,True):
            i = s.extreme(high)
            if i is not None:
                yield key(s)+[_t("Maximum") if high else _t("Minimum")]+s.record(i)+[STATES[s.state[i]]]


def csv_value(x):
    if isinstance(x, (float,np.floating)):
        return repr(float(x)).replace(".",DECIMAL)
    if isinstance(x,str) and x.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + x
    return x


def workbook(path,samples,description,style=None,selected=0,plots=True):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        raise ValueError(_t("This QGIS Python environment lacks openpyxl. Export as CSV instead."))
    book = Workbook()
    book.remove(book.active)
    def sheet(name, headers, rows):
        sh = book.create_sheet(name)
        sh.freeze_panes = "C2" if len(headers)>2 else "B2"
        sh.sheet_view.showGridLines = False
        sh.sheet_properties.pageSetUpPr.fitToPage = True
        sh.sheet_properties.tabColor = "147F78"
        sh.append(headers)
        widths = [max(13,len(h)+4) for h in headers]
        for cell in sh[1]:
            cell.font = Font(name="Calibri",bold=True,color="FFFFFF")
            cell.fill = PatternFill("solid",fgColor="163E51")
            cell.alignment = Alignment(vertical="center")
        sh.row_dimensions[1].height = 25
        fill = PatternFill("solid",fgColor="E7F4F2")
        for ri,row in enumerate(rows,2):
            for ci,v in enumerate(row,1):
                if isinstance(v,str):
                    v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]"," ",v)
                cell = sh.cell(ri,ci,v)
                if isinstance(v,str):
                    cell.data_type = "s"
                    widths[ci-1] = max(widths[ci-1],min(52,len(v)+3))
                if isinstance(v,float):
                    cell.number_format = "0.00000000" if headers[ci-1] in ("X","Y") else "0.0000####"
                    widths[ci-1] = max(widths[ci-1],20)
                if ri%2==0:
                    cell.fill = fill
                if name==_t("Method"):
                    cell.alignment = Alignment(wrap_text=True,vertical="center")
                    sh.row_dimensions[ri].height = 42
        if name==_t("Method"):
            widths=[28,103]
        else:
            sh.auto_filter.ref = sh.dimensions
        for n,w in enumerate(widths,1):
            sh.column_dimensions[get_column_letter(n)].width = w
    sheet(_t("Summary"),SUMMARY,(summary(s) for s in samples))
    sheet(_t("Extremes"),EXTREMES,extremes(samples))
    sheet(_t("Review"),READINGS,readings(samples,True))
    sheet(_t("Method"),["MapStats 0.6.1",_t("Criterion")],[
        (_t("Analysis"),description),
        ("N", _t("Each valid point or cell center has weight 1. N counts readings, which may be spatially dependent.")),
        (_t("Areas"), _t("Polygons in the same unit are merged before sampling. A point on a shared boundary can contribute to both areas.")),
        ("Raster", _t("The QGIS grid defines rows and columns. Location counts from 1 at the top left. X and Y mark the cell center.")),
        (_t("Points"), _t("FID at sampling time. Each part of a multipoint feature counts separately. Coordinates use the source CRS.")),
        (_t("Exclusions"), _t("Excluded readings leave the calculations, automatic reference and plot. Hidden readings leave only the plotted distribution. See Review for the current status.")),
        (_t("Extremes"), _t("One record per extreme. For ties, the minimum uses the first occurrence and the maximum the last in a stable sort by value.")),
        (_t("SD and MAD"), _t("Population standard deviation uses divisor N. MAD is the unscaled median of absolute deviations from the median.")),
        (_t("Quartiles and percentiles"), _t("Linear interpolation at (N − 1) × p. IQR = Q3 − Q1. P05 and P95 are the 5th and 95th percentiles.")),
        (_t("Excel charts"), _t("Editable XY series use QGIS quartiles for visible readings. Edit the boxes in Boxes and outliers in Plot data. Readings contains a snapshot of visible values. Editing it will not recalculate tables.")),
        ("Boxplot", _t("Whiskers reach the observed extremes within [Q1 − 1.5 IQR, Q3 + 1.5 IQR]. Outliers beyond these bounds remain in the sample by default."))
    ])
    if plots:
        from .excel_charts import build_sheets
        build_sheets(book,samples,style,selected)
        book.active=book[_t("By area")]
    # Older Office validators expect font name and family after color.
    # Reorder copies within this workbook to preserve global QGIS fonts.
    from copy import copy
    fonts=getattr(book,"_fonts",())
    for i,original in enumerate(fonts):
        face=copy(original)
        order={"sz":1,"color":2,"name":3,"family":4,"charset":5,"scheme":6}
        face.__elements__=tuple(sorted(face.__elements__,key=lambda x:order.get(x,0)))
        fonts[i]=face
    book.save(path)


def save(path, kind, results, description,style=None,selected=0):
    samples = [s for group in results.values() for s in group]
    fd,temp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)),suffix=".tmp")
    os.close(fd)
    try:
        if kind in ("xlsx","tables"):
            yield _t("Creating workbook…")
            workbook(temp,samples,description,style,selected,kind=="xlsx")
        else:
            with open(temp,"w",encoding="utf-8-sig",newline="") as file:
                writer = csv.writer(file,delimiter=CSV_DELIMITER)
                raw = kind=="raw"
                writer.writerow(READINGS if raw else SUMMARY)
                rows = readings(samples) if raw else (summary(s) for s in samples)
                for j,line in enumerate(rows,1):
                    writer.writerow([csv_value(v) for v in line])
                    if j%5000==0:
                        yield _t("Exporting · {0:,} rows").format(j)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return path
