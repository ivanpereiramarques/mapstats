"""Fit per observation, cluster spatially and optionally interpolate."""
from .i18n import translate as _t
import os
import math
from collections import defaultdict
import numpy as np
from qgis.PyQt.QtCore import QMetaType
from qgis.core import (QgsPoint,QgsPointXY,QgsGeometry,QgsFeature,QgsField,QgsVectorLayer,
    QgsRasterLayer,QgsMarkerSymbol,QgsFillSymbol,QgsCoordinateReferenceSystem,QgsWkbTypes,
    QgsUnitTypes,QgsFeatureRequest,QgsCategorizedSymbolRenderer,QgsRendererCategory,NULL)
from .spatial import project,Grid
from .formulas import point_value,source_keys
from .distance import Model,decluster
from .raster_search import transform,envelope,dist_file,NODATA

def pointkey(s,i):
    return int(s.ids[i]),float(s.xs[i]),float(s.ys[i])

def paired(samples):
    maps=[]
    for s in samples:
        maps.append({pointkey(s,i):float(s.v[i]) for i in np.flatnonzero(s.active)})
    common=maps[0].keys()
    for other in maps[1:]:
        common=common & other.keys()
    keys=sorted(common)
    return keys,np.asarray([[m[k] for m in maps] for k in keys],float)

def metric_crs(src,ref):
    if not src.isGeographic() and src.mapUnits()==QgsUnitTypes.DistanceMeters:
        return src
    ll=transform(src,QgsCoordinateReferenceSystem('EPSG:4326')).transform(ref.boundingBox().center())
    if not -80<=ll.y()<=84:
        raise ValueError(_t("Use a projected layer with meter units at this latitude."))
    zone=max(1,min(60,math.floor((ll.x()+180)/6)+1))
    return QgsCoordinateReferenceSystem(f"EPSG:{(32600 if ll.y()>=0 else 32700)+zone}")

def groups(xy,link):
    # Search the local 3 by 3 grid. Link neighbors within the distance threshold.
    occupied=defaultdict(list)
    parent=list(range(len(xy)))
    def find(k):
        while parent[k]!=k:
            parent[k]=parent[parent[k]]
            k=parent[k]
        return k
    for i,(x,y) in enumerate(xy):
        gx,gy=math.floor(x/link),math.floor(y/link)
        for a in (gx-1,gx,gx+1):
            for b in (gy-1,gy,gy+1):
                for j in occupied.get((a,b),()):
                    xx,yy=xy[j]
                    if (x-xx)**2+(y-yy)**2<=link**2:
                        aa,bb=find(i),find(j)
                        if aa!=bb:
                            parent[aa]=bb
        occupied[(gx,gy)].append(i)
        if i%500==0:
            yield _t("Grouping {0:,} of {1:,} observations…").format(i, len(xy))
    clusters=defaultdict(list)
    for i in range(len(parent)):
        clusters[find(i)].append(i)
    return list(clusters.values())

def field(name,kind):
    try:
        return QgsField(name,kind)
    except TypeError:
        from qgis.PyQt.QtCore import QVariant
        return QgsField(name,QVariant.Type(kind))

def interpolate(coords,distances,crs,step,radius,label,ref=None):
    try:
        from scipy.spatial import cKDTree
    except ImportError:
        raise ValueError(_t("Only IDW interpolation requires SciPy here. Clear the surface option to use the points."))
    from .spatial import shape_layer,mask
    coords=np.asarray(coords)
    distances=np.asarray(distances)
    tree=cKDTree(coords)
    left,bottom=coords.min(axis=0)-step/2
    right,top=coords.max(axis=0)+step/2
    nx,ny=math.ceil((right-left)/step),math.ceil((top-bottom)/step)
    g=Grid(nx,ny,left,top,step,step)
    dsref=shape_layer(ref,crs) if ref is not None else None
    path,ds=dist_file(g,crs,0,0,nx,ny)
    try:
        for y in range(0,ny,256):
            for x in range(0,nx,256):
                w,h=min(nx-x,256),min(ny-y,256)
                iy,ix=np.indices((h,w))
                q=np.column_stack([left+(ix.ravel()+x+.5)*step,top-(iy.ravel()+y+.5)*step])
                d,idx=tree.query(q,k=8,distance_upper_bound=radius)
                hit=d==0
                weight=np.where(np.isfinite(d),1/np.maximum(d,1e-12)**2,0)
                exact=hit.any(axis=1)
                weight[exact]=hit[exact]
                sums=weight.sum(axis=1)
                arr=np.full(len(q),NODATA)
                ok=sums>0
                arr[ok]=(distances[np.minimum(idx[ok],len(distances)-1)]*weight[ok]).sum(axis=1)/sums[ok]
                arr=arr.reshape(h,w)
                if dsref is not None:
                    arr[mask(dsref,crs,g,x,y,w,h)]=NODATA
                if ds.GetRasterBand(1).WriteArray(arr.astype('float32'),x,y):
                    raise ValueError(_t("Could not write the interpolated surface."))
                yield _t("Interpolating distances with IDW · row {0}/{1}").format(y + 1, ny)
        ds.FlushCache()
        ds=None
        out=QgsRasterLayer(path,_t("IDW distance · ")+label)
        if not out.isValid():
            raise ValueError(_t("Could not open the distance raster."))
        path=None
        return out
    finally:
        ds=None
        if path and os.path.exists(path):
            os.unlink(path)

def run(samples,ranges,label,shape,src_crs,opts):
    c=samples[0].channel
    layer=c.layer
    if any(s.channel.layer.id()!=layer.id() or s.channel.raster for s in samples):
        raise ValueError(_t("Choose fields from one point layer."))
    if layer.crs()!=c.crs:
        raise ValueError(_t("The point CRS changed. Run the analysis again."))
    ref=project(shape,src_crs,c.crs)
    crs=metric_crs(c.crs,ref)
    tr=transform(c.crs,crs)
    def metric(x,y):
        pt=tr.transform(float(x),float(y))
        return pt.x(),pt.y()
    engine=QgsGeometry.createGeometryEngine(ref.constGet())
    engine.prepareGeometry()
    channels=[s.channel for s in samples]
    keys=[ch.key for ch in channels]
    fields=source_keys(channels)
    line=opts.get("line")
    link=opts["link"]
    minlines=opts["minlines"] if line else 1
    if any(layer.fields().indexFromName(name)<0 for name in fields+([line] if line else [])):
        raise ValueError(_t("A field was removed. Run the analysis again."))
    train=weights=None
    if opts["kind"]:
        ids,train=paired(samples)
        if ids:
            weights=decluster([metric(x,y) for _,x,y in ids],opts["weight"])
    model=Model(opts["kind"],ranges,train,weights,opts["percentile"],opts["cut"])
    info=model.description()
    excluded={pointkey(s,i) for s in samples for i in np.flatnonzero(~s.active)}
    req=QgsFeatureRequest()
    if opts["view"]:
        req.setFilterRect(envelope(*opts["view"],c.crs))
    req.setSubsetOfAttributes(list(set(fields+([line] if line else []))),layer.fields())
    records=[]
    coords=[]
    matrix=[]
    for j,feat in enumerate(layer.getFeatures(req)):
        if j%2000==0:
            yield _t("Checking {0:,} acquisition records…").format(j)
        vals=[point_value(ch,feat) for ch in channels]
        if any(v is None or v==NULL or not math.isfinite(float(v)) for v in vals):
            continue
        lineid=str(feat[line]).strip() if line and feat[line]!=NULL else ""
        geometry=feat.geometry()
        if geometry.isEmpty():
            continue
        for p in geometry.vertices():
            x,y=p.x(),p.y()
            if (feat.id(),x,y) in excluded or (opts["omit"] and engine.intersects(QgsPoint(x,y))):
                continue
            records.append((feat.id(),x,y,lineid))
            coords.append(metric(x,y))
            matrix.append(vals)
    if not records:
        raise ValueError(_t("No complete points in the search area. Check the extent, fields and reference."))
    dist,ok=model.classify(np.asarray(matrix,float))
    if opts.get("report"):
        from .coverage import Coverage
        report=Coverage(opts,src_crs,c.crs,label)
        yield from report.points(records,ok)
        detail=" | ".join(k if model.kind else f"{k} [{l:g}, {u:g}]" for k,(l,u) in zip(keys,ranges))
        return report.result(info+" | "+layer.name()+" | "+detail,bool(opts["view"]))
    matched=np.flatnonzero(ok)
    ids=np.zeros(len(records),int)
    clusters=yield from groups([coords[i] for i in matched],link)
    poly=QgsVectorLayer("MultiPolygon",_t("Point targets · ")+label,"memory")
    poly.setCrs(crs)
    ty=QMetaType.Type
    pp=poly.dataProvider()
    pp.addAttributes([field(k,t) for k,t in [('alvo',ty.Int),('referencia',ty.QString),
        ('n_pontos',ty.Int),('n_linhas',ty.Int),('ligacao_m',ty.Double),('dist_media',ty.Double),
        ('criterios',ty.QString),('origem',ty.QString)]])
    poly.updateFields()
    for i,alias in enumerate(['Target', 'Reference', 'Point count', 'Line count', 'Link distance (m)', 'Mean distance', 'Criteria', 'Source']):
        poly.setFieldAlias(i,_t(alias))
    details=info+" | "+" · ".join(k if model.kind else f"{k} [{l}, {u}]" for k,(l,u) in zip(keys,ranges))
    details+=_t(" | line={0} · min. lines={1} · min. points={2} · weight (m)={3}").format(line or '—', minlines, opts['minimum'], opts['weight'] if model.kind else 0)
    number=0
    for group in clusters:
        if len(group)<opts["minimum"]:
            continue
        orig=matched[group]
        lines={records[i][3] for i in orig if records[i][3]}
        if minlines>1 and len(lines)<minlines:
            continue
        number+=1
        ids[orig]=number
        pts=[QgsPointXY(*coords[i]) for i in orig]
        geo=QgsGeometry.fromMultiPointXY(pts).buffer(link/2,10)
        if opts["omit"]:
            geo=geo.difference(project(ref,c.crs,crs))
        if geo.isEmpty():
            raise ValueError(_t("Could not outline a cluster."))
        if not geo.isGeosValid():
            geo=geo.makeValid()
        geo.convertToMultiType()
        f=QgsFeature(poly.fields())
        f.setGeometry(geo)
        f.setAttributes([number,label,len(group),len(lines),link,float(np.mean(dist[orig])),details,opts["context"]])
        if not pp.addFeatures([f])[0]:
            raise ValueError(_t("Could not write a point target."))
        yield _t("Outlining target {0} · {1} readings").format(number, len(orig))
    poly.updateExtents()
    poly.renderer().setSymbol(QgsFillSymbol.createSimple({"color":"235,153,22,58","outline_color":"#b94a13","outline_width":"0.5"}))
    points=QgsVectorLayer("Point",_t("Similarity · ")+label+" · "+info,"memory")
    points.setCrs(c.crs)
    out=points.dataProvider()
    out.addAttributes([field(k,t) for k,t in [('fid_fonte',ty.LongLong),('linha',ty.QString),
        ('distancia',ty.Double),('compativel',ty.Int),('alvo',ty.Int),('referencia',ty.QString)]+[("v_"+k,ty.Double) for k in keys]])
    points.updateFields()
    for i,alias in enumerate(['Source FID', 'Line', 'Distance', 'Matching', 'Target', 'Reference']):
        points.setFieldAlias(i,_t(alias))
    batch=[]
    for i,(fid,x,y,lid) in enumerate(records):
        f=QgsFeature(points.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x,y)))
        f.setAttributes([fid,lid,float(dist[i]),int(ok[i]),int(ids[i]),label]+matrix[i])
        batch.append(f)
        if len(batch)>=4000 or i==len(records)-1:
            if not out.addFeatures(batch)[0]:
                raise ValueError(_t("Could not create the point layer."))
            batch.clear()
            yield _t("Creating layer · {0:,} of {1:,}").format(i + 1, len(records))
    points.setCustomProperty("GeoZonal/criterios",details)
    points.updateExtents()
    cats=[QgsRendererCategory(k,QgsMarkerSymbol.createSimple({"name":"circle","color":col,
             "outline_style":"no","size":size}),name) for k,col,size,name in
          [(0,"#87939d","1",_t("Outside criteria")),(1,"#df5418","2",_t("Matching"))]]
    points.setRenderer(QgsCategorizedSymbolRenderer("compativel",cats))
    layers=[]
    if opts.get('surface'):
        layers.append((yield from interpolate(coords,dist,crs,opts["idw_pixel"],link,label,
                          project(ref,c.crs,crs) if opts["omit"] else None)))
    if number:
        layers.append(poly)
    layers.append(points)
    return layers,_t("Targets {0} · {1:,}/{2:,} matching points · {3}").format(number, len(matched), len(records), info)
