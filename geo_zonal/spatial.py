"""Block sampling. The interface advances generators on the QGIS thread."""
from .i18n import translate as _t
import math
from collections import defaultdict
from dataclasses import dataclass
import numpy as np
from osgeo import gdal, ogr, osr
from qgis.core import (QgsCoordinateTransform, QgsFeatureRequest, QgsGeometry, QgsPoint,
                       QgsProject, QgsRectangle, QgsWkbTypes, NULL)
from .stats import Sample
from .formulas import point_value,source_keys,raster_value,prepare

TILE = 512
TYPES = {1:"u1", 2:"u2", 3:"i2", 4:"u4", 5:"i4", 6:"f4", 7:"f8", 14:"i1"}


def number(t):
    return t.value if hasattr(t, 'value') else int(t)


def valid_layer(layer):
    if not layer.isValid() or not layer.crs().isValid():
        raise ValueError(_t("Check the layer and CRS for {0}.").format(layer.name()))


@dataclass(frozen=True)
class Grid:
    nx: int
    ny: int
    left: float
    top: float
    dx: float
    dy: float

    @classmethod
    def read(cls, layer):
        valid_layer(layer)
        n, m, e = layer.width(), layer.height(), layer.extent()
        if n <= 0 or m <= 0 or e.isEmpty():
            raise ValueError(_t("{0} has no fixed grid size.").format(layer.name()))
        return cls(n, m, e.xMinimum(), e.yMaximum(), e.width()/n, e.height()/m)

    def rect(self, x, y, w, h):
        return QgsRectangle(self.left+x*self.dx, self.top-(y+h)*self.dy,
                            self.left+(x+w)*self.dx, self.top-y*self.dy)

    def transform(self, x, y):
        return (self.left+x*self.dx, self.dx, 0, self.top-y*self.dy, 0, -self.dy)

    def window(self, rect):
        return (max(0, math.floor((rect.xMinimum()-self.left)/self.dx)),
                max(0, math.floor((self.top-rect.yMaximum())/self.dy)),
                min(self.nx, math.ceil((rect.xMaximum()-self.left)/self.dx)),
                min(self.ny, math.ceil((self.top-rect.yMinimum())/self.dy)))

    def offset(self, other):
        x, y = (self.left-other.left)/other.dx, (other.top-self.top)/other.dy
        if (abs(self.dx/other.dx-1)*max(self.nx,other.nx) > 1e-5 or
            abs(self.dy/other.dy-1)*max(self.ny,other.ny) > 1e-5 or
            abs(x-round(x)) > 1e-5 or abs(y-round(y)) > 1e-5):
            raise ValueError(_t("Grids differ. Use Align rasters in QGIS and run the analysis again."))
        return round(x), round(y)


def read(ch, x, y, w, h):
    if ch.calc:
        return raster_value(ch,x,y,w,h)
    block = ch.layer.dataProvider().block(ch.key, ch.grid.rect(x,y,w,h), w, h)
    if not block or not block.isValid() or block.isEmpty():
        raise ValueError(_t("Failed to read {0} at row {1}, column {2}.").format(ch.name, y + 1, x + 1))
    dtype = TYPES.get(number(block.dataType()))
    if not dtype:
        raise ValueError(_t("{0} is not a real-valued numeric band.").format(ch.name))
    a = np.frombuffer(block.data(), dtype=dtype, count=w*h).astype(np.float64)
    if block.hasNoDataValue():
        a[a == block.noDataValue()] = np.nan
    elif block.hasNoData():
        invalid = np.fromiter((block.isNoData(i) for i in range(w*h)), bool, count=w*h)
        a[invalid] = np.nan
    a[~np.isfinite(a)] = np.nan
    return a.reshape(h, w)


def zones(layer, selected, field, grouped):
    valid_layer(layer)
    if grouped and not field:
        raise ValueError(_t("Choose a map unit field."))
    if selected and not layer.selectedFeatureCount():
        raise ValueError(_t("Select polygons on the map or clear Selected only."))
    features = layer.getSelectedFeatures() if selected else layer.getFeatures()
    groups = defaultdict(list)
    for j, f in enumerate(features):
        geom = f.geometry()
        if geom.isEmpty() or not geom.isGeosValid():
            raise ValueError(_t("Polygon FID {0} is empty or invalid. Check its geometry.").format(f.id()))
        if QgsWkbTypes.isCurvedType(geom.wkbType()):
            geom.convertToStraightSegment()
        value = f[field] if field else None
        label = "" if value is None or value == NULL else str(value).strip()
        if grouped and not label:
            raise ValueError(_t("FID {0} has no value for {1}. Select areas with a unit value.").format(f.id(), field))
        if not grouped:
            label = (label + " · " if label else "") + f"FID {f.id()}"
        groups[label].append(geom)
        if j % 200 == 0:
            yield _t("Checking polygons · {0}").format(j + 1)
    if not groups:
        raise ValueError(_t("The layer contains no polygons."))
    result = {}
    for label, parts in sorted(groups.items()):
        if len(parts)>1:
            yield _t("Merging {0} polygons · {1}").format(len(parts), label)
        geom = QgsGeometry.unaryUnion(parts) if len(parts)>1 else parts[0]
        if geom.isEmpty() or not geom.isGeosValid():
            raise ValueError(_t("Could not merge geometries for ") + label)
        result[label] = geom
    return result


def project(geom, src, dst):
    g = QgsGeometry(geom)
    if src != dst:
        transform = QgsCoordinateTransform(src, dst, QgsProject.instance().transformContext())
        if number(g.transform(transform)) != 0:
            raise ValueError(_t("Coordinate transformation failed."))
    return g


def shape_layer(geom, crs):
    sr = osr.SpatialReference()
    sr.ImportFromWkt(crs.toWkt())
    sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    ds = (ogr.GetDriverByName("MEM") or ogr.GetDriverByName("Memory")).CreateDataSource("")
    layer = ds.CreateLayer("area", sr, ogr.wkbUnknown)
    feat = ogr.Feature(layer.GetLayerDefn())
    shape = ogr.CreateGeometryFromWkb(bytes(geom.asWkb()))
    if shape is None:
        raise ValueError(_t("Incompatible geometry."))
    feat.SetGeometry(shape)
    if layer.CreateFeature(feat):
        raise ValueError(_t("Could not copy the polygon."))
    return ds


def mask(ds, crs, g, x, y, w, h):
    mem = gdal.GetDriverByName("MEM").Create("", w, h, 1, gdal.GDT_Byte)
    mem.SetGeoTransform(g.transform(x,y))
    mem.SetProjection(crs.toWkt())
    layer = ds.GetLayer(0)
    layer.ResetReading()
    if gdal.RasterizeLayer(mem, [1], layer, burn_values=[1]) != 0:
        raise ValueError(_t("Could not rasterize the area."))
    return mem.GetRasterBand(1).ReadAsArray().astype(bool)


def tiles(geom, g):
    # Skip empty space between scattered outcrops of one unit.
    covered = set()
    for part in geom.constParts():
        a,b,c,d = g.window(part.boundingBox())
        if c > a and d > b:
            for y in range(b//TILE, (d-1)//TILE+1):
                for x in range(a//TILE, (c-1)//TILE+1):
                    covered.add((y*TILE,x*TILE))
    return sorted(covered)


def raster_samples(label, channels, geom):
    g = channels[0].grid
    ds = shape_layer(geom, channels[0].crs)
    blocks = tiles(geom,g)
    chunks = [([],[]) for c in channels]
    count = 0
    for k, (y,x) in enumerate(blocks):
        w,h = min(TILE,g.nx-x),min(TILE,g.ny-y)
        inside = mask(ds, channels[0].crs, g, x, y, w, h)
        rr,cc = np.nonzero(inside)
        if rr.size:
            ids = (rr.astype('int64')+y)*g.nx + cc+x
            count += rr.size
            for ch, (values,indices) in zip(channels,chunks):
                v = read(ch,x,y,w,h)[inside]
                ok = np.isfinite(v)
                values.append(v[ok])
                indices.append(ids[ok])
        yield _t("{0} · {1} · block {2}/{3}").format(label, channels[0].layer.name(), k + 1, len(blocks))
    result = []
    for ch,(values,indices) in zip(channels,chunks):
        v = np.concatenate(values) if values else []
        result.append(Sample(label,ch,v,np.concatenate(indices) if indices else [],missing=count-len(v)))
        yield _t("{0} · {1} · {2:,} valid cells").format(label, ch.name, len(v))
    return result


def point_samples(label, channels, geom):
    engine = QgsGeometry.createGeometryEngine(geom.constGet())
    engine.prepareGeometry()
    layer = channels[0].layer
    req = QgsFeatureRequest().setFilterRect(geom.boundingBox())
    req.setSubsetOfAttributes(source_keys(channels),layer.fields())
    ids, xs, ys = [],[],[]
    fields = [[] for c in channels]
    for k,f in enumerate(layer.getFeatures(req)):
        if k%2000 == 0:
            yield _t("{0} · {1} · {2:,} records checked").format(label, layer.name(), k)
        if not f.hasGeometry():
            continue
        point_geom = f.geometry()
        for p in point_geom.vertices():
            if not engine.intersects(QgsPoint(p.x(),p.y())):
                continue
            ids.append(f.id())
            xs.append(p.x())
            ys.append(p.y())
            for ch, numbers in zip(channels,fields):
                numbers.append(point_value(ch,f))
    result = []
    for ch, v in zip(channels,fields):
        valid = np.isfinite(v)
        result.append(Sample(label,ch,np.asarray(v)[valid],np.asarray(ids)[valid],
                             np.asarray(xs)[valid],np.asarray(ys)[valid],len(ids)-valid.sum()))
        yield _t("{0} · {1} · {2:,} valid points").format(label, ch.name, valid.sum())
    return result


def analyze(layer, selected, field, grouped, channels):
    if not channels:
        raise ValueError(_t("Select at least one raster band or a numeric point field."))
    shapes = yield from zones(layer, selected, field, grouped)
    by_source = defaultdict(list)
    for ch in channels:
        valid_layer(ch.layer)
        if ch.raster:
            ch.grid = Grid.read(ch.layer)
        by_source[ch.layer.id()].append(ch)
    yield from prepare(channels)
    results = {c.name: [] for c in channels}
    for n,(label,shape) in enumerate(shapes.items(),1):
        for src in by_source.values():
            geom = project(shape,layer.crs(),src[0].crs)
            fn = raster_samples if src[0].raster else point_samples
            samples = yield from fn(label,src,geom)
            for s in samples:
                results[s.channel.name].append(s)
        yield _t("Areas completed · {0}/{1}").format(n, len(shapes))
    return results,shapes
