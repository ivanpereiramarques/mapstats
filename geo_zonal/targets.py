"""Intersect aligned channels and polygonize contiguous matching cells."""
from .i18n import translate as _t
import math
import numpy as np
from osgeo import gdal, ogr
from qgis.core import (QgsField, QgsFeature, QgsGeometry, QgsVectorLayer, QgsWkbTypes,
                       QgsFillSymbol)
from qgis.PyQt.QtCore import QMetaType
from .stats import match
from .spatial import Grid, mask, project, read, shape_layer, TILE


def search(rules, label, min_size=4, reference=None, view=None, context=""):
    if not rules:
        raise ValueError(_t("Select one or more raster bands."))
    primary = rules[0][0]
    g = primary.grid
    crs = primary.crs
    offsets = []
    x0, y0, x1, y1 = (0,0,g.nx,g.ny) if view is None else g.window(view)
    for ch,lo,hi in rules:
        if not ch.raster or ch.crs != crs:
            raise ValueError(_t("Use rasters in the same CRS. Align the grids before searching."))
        if ch.layer.crs() != crs or Grid.read(ch.layer) != ch.grid:
            raise ValueError(_t("The grid changed. Run the analysis again."))
        if not (math.isfinite(lo) and math.isfinite(hi)) or lo > hi:
            raise ValueError(_t("Check bounds for ") + ch.name)
        ox,oy = g.offset(ch.grid)
        offsets.append((ox,oy))
        x0,y0 = max(x0,-ox),max(y0,-oy)
        x1,y1 = min(x1,ch.grid.nx-ox),min(y1,ch.grid.ny-oy)
    w,h = x1-x0,y1-y0
    if w <= 0 or h <= 0:
        raise ValueError(_t("No shared area in the selected extent."))
    omit = None
    if reference is not None:
        geom,src = reference
        omit = shape_layer(project(geom,src,crs),crs)
    yield _t("Checking {0:,} cells in the shared area").format(w * h)
    ds = gdal.GetDriverByName("MEM").Create("", w,h,1,gdal.GDT_Byte)
    if ds is None:
        raise MemoryError(_t("Zoom in and use the visible extent."))
    ds.SetGeoTransform(g.transform(x0,y0))
    ds.SetProjection(crs.toWkt())
    b = ds.GetRasterBand(1)
    total = 0
    for y in range(y0,y1,TILE):
        for x in range(x0,x1,TILE):
            tw,th = min(TILE,x1-x),min(TILE,y1-y)
            arrays = [read(ch,x+ox,y+oy,tw,th) for (ch,_,_),(ox,oy) in zip(rules,offsets)]
            ok = match(arrays,[(l,u) for _,l,u in rules])
            if omit is not None:
                ok &= ~mask(omit,crs,g,x,y,tw,th)
            total += int(ok.sum())
            if b.WriteArray(ok.astype("uint8"), x-x0,y-y0) != 0:
                raise ValueError(_t("Could not build the search mask."))
            yield _t("Search · {0:.0f}% · {1:,} matching cells").format(100 * ((y - y0) * w + (x + tw - x0) * th) / (w * h), total)
    desc = " | ".join(f"{ch.label} [{lo!r}, {hi!r}]" for ch,lo,hi in rules)
    return (yield from polygonize(b,total,g,crs,label,min_size,desc,omit is not None,view is not None,context))


def polygonize(b,total,g,crs,label,min_size,desc,omit,view,context):
    if not total:
        return None, 0, 0
    yield _t("Outlining patches · {0:,} cells before size filtering").format(total)
    vec = (ogr.GetDriverByName("MEM") or ogr.GetDriverByName("Memory")).CreateDataSource("")
    shapes = vec.CreateLayer("matches", None, ogr.wkbPolygon)
    if gdal.Polygonize(b,b,shapes,-1,[],callback=None) != 0:
        raise ValueError(_t("Could not polygonize the mask."))
    out = QgsVectorLayer("MultiPolygon", "MapStats · " + label, "memory")
    out.setCrs(crs)
    provider = out.dataProvider()
    types = QMetaType.Type
    def field(name,t):
        try:
            return QgsField(name,t)
        except TypeError:
            from qgis.PyQt.QtCore import QVariant
            return QgsField(name,QVariant.Type(t))
    provider.addAttributes([field(k,t) for k,t in (
        ("alvo",types.Int),("referencia",types.QString),("celulas",types.LongLong),
        ("criterios",types.QString),("min_cel",types.Int),("sem_ref",types.Int),
        ("escopo",types.QString),("origem",types.QString))])
    out.updateFields()
    for i,alias in enumerate(['Target', 'Reference', 'Cells', 'Criteria', 'Min. cells', 'Reference excluded', 'Scope', 'Source']):
        out.setFieldAlias(i,_t(alias))
    batch = []
    n = kept = 0
    shapes.ResetReading()
    for j,part in enumerate(shapes):
        if j % 500 == 0:
            yield _t("Filtering patches · {0:,} of {1:,}").format(j, shapes.GetFeatureCount())
        polygon = part.GetGeometryRef()
        size = int(round(polygon.GetArea()/(g.dx*g.dy)))
        if size < min_size:
            continue
        geom = QgsGeometry()
        geom.fromWkb(bytes(polygon.ExportToWkb()))
        if not geom.isGeosValid():
            geom = geom.makeValid()
            if QgsWkbTypes.geometryType(geom.wkbType()) != QgsWkbTypes.PolygonGeometry:
                geom.convertGeometryCollectionToSubclass(QgsWkbTypes.PolygonGeometry)
        geom.convertToMultiType()
        if geom.isEmpty() or not geom.isGeosValid():
            raise ValueError(_t("A patch produced invalid geometry. Reduce the extent."))
        f = QgsFeature(out.fields())
        f.setGeometry(geom)
        n += 1
        kept += size
        f.setAttributes([n,label,size,desc,min_size,int(bool(omit)),
                         _t("Map") if view else _t("Shared area"),context])
        batch.append(f)
        if len(batch) == 500:
            if not provider.addFeatures(batch)[0]:
                raise ValueError(_t("Could not create polygons."))
            batch.clear()
    if batch and not provider.addFeatures(batch)[0]:
        raise ValueError(_t("Could not create polygons."))
    if n == 0:
        return None, total, 0
    out.updateExtents()
    symbol = QgsFillSymbol.createSimple({"color":"248,164,49,58","outline_color":"201,79,22,255",
                                          "outline_width":"0.55"})
    out.renderer().setSymbol(symbol)
    return out,total,kept
