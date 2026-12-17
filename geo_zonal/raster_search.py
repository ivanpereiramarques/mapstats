"""Search a common grid while preserving the original rasters."""
from .i18n import translate as _t
import math
import os
import numpy as np
from osgeo import gdal
from qgis.core import (QgsCoordinateTransform,QgsProject,QgsPointXY,QgsRasterLayer,
                       QgsProcessingUtils,QgsRectangle)
from .spatial import Grid,read,mask,project,shape_layer,tiles,TILE
from .distance import Model
from .targets import polygonize

RESAMPLING=[_t("Nearest neighbor"),"Bilinear",_t("Area-weighted average"),_t("Require alignment")]
ALG=[gdal.GRA_NearestNeighbour,gdal.GRA_Bilinear,gdal.GRA_Average]
NODATA=-3.4028234663852886e38

def transform(src,dst):
    return QgsCoordinateTransform(src,dst,QgsProject.instance().transformContext())

def envelope(rect,src,dst):
    if src==dst:
        return rect
    return transform(src,dst).transformBoundingBox(rect)

def pixel_area(ch,dst):
    g=ch.grid
    if ch.crs==dst:
        return g.dx*g.dy
    t=transform(ch.crs,dst)
    x,y=g.left+.5*g.nx*g.dx,g.top-.5*g.ny*g.dy
    a,b,c=t.transform(x,y),t.transform(x+g.dx,y),t.transform(x,y-g.dy)
    return abs((b.x()-a.x())*(c.y()-a.y())-(c.x()-a.x())*(b.y()-a.y()))

def choose(channels,ref=None):
    if ref is not None and ref in channels:
        return ref
    return max(channels,key=lambda c: pixel_area(c,channels[0].crs))

def mem(grid,crs,x,y,w,h):
    ds=gdal.GetDriverByName("MEM").Create("",w,h,1,gdal.GDT_Float64)
    ds.SetGeoTransform(grid.transform(x,y))
    ds.SetProjection(crs.toWkt())
    b=ds.GetRasterBand(1)
    b.SetNoDataValue(float('nan'))
    b.Fill(float('nan'))
    return ds

class Sampler:
    def __init__(self,sample,g,crs,method):
        ch=sample.channel
        if ch.layer.crs()!=ch.crs or Grid.read(ch.layer)!=ch.grid:
            raise ValueError(_t("The grid changed. Run the analysis again."))
        self.ch,self.g,self.crs,self.method=ch,g,crs,method
        self.excluded=sample.ids[sample.state==2]
        self.offset=None
        if crs==ch.crs:
            try:
                self.offset=g.offset(ch.grid)
            except ValueError:
                if method==3:
                    raise
        elif method==3:
            raise ValueError(_t("Use the same CRS or enable resampling."))
        self.warped=self.offset is None

    def native(self,x,y,w,h):
        a=read(self.ch,x,y,w,h)
        if self.excluded.size:
            rr,cc=np.divmod(self.excluded,self.ch.grid.nx)
            keep=(rr>=y)&(rr<y+h)&(cc>=x)&(cc<x+w)
            a[rr[keep]-y,cc[keep]-x]=np.nan
        return a

    def get(self,x,y,w,h):
        src=self.ch.grid
        if self.offset is not None:
            ox,oy=self.offset
            if x+ox>=0 and y+oy>=0 and x+ox+w<=src.nx and y+oy+h<=src.ny:
                return self.native(x+ox,y+oy,w,h)
        rect=envelope(self.g.rect(x,y,w,h),self.crs,self.ch.crs)
        x0,y0,x1,y1=src.window(rect)
        if x1<=x0 or y1<=y0:
            return np.full((h,w),np.nan)
        if (x1-x0)*(y1-y0)>5000000 and max(h,w)>1:
            if w>=h:
                mid=w//2
                return np.hstack((self.get(x,y,mid,h),self.get(x+mid,y,w-mid,h)))
            mid=h//2
            return np.vstack((self.get(x,y,w,mid),self.get(x,y+mid,w,h-mid)))
        pad=max(2,math.ceil(2*max((x1-x0)/w,(y1-y0)/h))) if self.method==1 else 1
        x0,y0=max(0,x0-pad),max(0,y0-pad)
        x1,y1=min(src.nx,x1+pad),min(src.ny,y1+pad)
        a=mem(src,self.ch.crs,x0,y0,x1-x0,y1-y0)
        a.GetRasterBand(1).WriteArray(self.native(x0,y0,x1-x0,y1-y0))
        b=mem(self.g,self.crs,x,y,w,h)
        if gdal.ReprojectImage(a,b,None,None,ALG[self.method if self.method!=3 else 0]):
            raise ValueError(_t("Could not resample ")+self.ch.name)
        return b.GetRasterBand(1).ReadAsArray()

def grid_window(channels,base,res):
    crs=base.crs
    g=base.grid
    if res>0:
        g=Grid(math.ceil(g.nx*g.dx/res),math.ceil(g.ny*g.dy/res),g.left,g.top,res,res)
    x0,y0,x1,y1=0,0,g.nx,g.ny
    for c in channels:
        rect=envelope(c.grid.rect(0,0,c.grid.nx,c.grid.ny),c.crs,crs)
        a,b,d,e=g.window(rect)
        x0,y0,x1,y1=max(x0,a),max(y0,b),min(x1,d),min(y1,e)
    if x1<=x0 or y1<=y0:
        raise ValueError(_t("The channels have no shared area."))
    return Grid(x1-x0,y1-y0,g.left+x0*g.dx,g.top-y0*g.dy,g.dx,g.dy)

def dist_file(g,crs,x,y,w,h):
    path=QgsProcessingUtils.generateTempFilename(_t("MapStats_distance.tif"))
    ds=gdal.GetDriverByName("GTiff").Create(path,w,h,1,gdal.GDT_Float32,options=["TILED=YES","COMPRESS=DEFLATE","BIGTIFF=IF_SAFER"])
    if ds is None:
        raise ValueError(_t("Could not create the temporary raster."))
    ds.SetGeoTransform(g.transform(x,y))
    ds.SetProjection(crs.toWkt())
    ds.GetRasterBand(1).SetNoDataValue(NODATA)
    return path,ds

def run(samples,ranges,label,shape,src_crs,opts):
    channels=[s.channel for s in samples]
    base=choose(channels,opts.get("base"))
    crs=base.crs
    method=opts["resampling"]
    g=grid_window(channels,base,opts["pixel"])
    readers=[Sampler(s,g,crs,method) for s in samples]
    ref=project(shape,src_crs,crs)
    area=shape_layer(ref,crs)
    def block(x,y,w,h):
        return np.stack([r.get(x,y,w,h) for r in readers],axis=2)
    train=None
    if opts["kind"]:
        parts=[]
        for y,x in tiles(ref,g):
            w,h=min(TILE,g.nx-x),min(TILE,g.ny-y)
            inside=mask(area,crs,g,x,y,w,h)
            if inside.any():
                a=block(x,y,w,h)[inside]
                parts.append(a[np.isfinite(a).all(axis=1)])
            yield _t("Combining reference readings on the search grid…")
        train=np.concatenate(parts) if parts else []
    model=Model(opts["kind"],ranges,train,percentile=opts["percentile"],cut=opts["cut"])
    view=opts.get("view")
    x0,y0,x1,y1=(0,0,g.nx,g.ny) if not view else g.window(envelope(*view,crs))
    w,h=x1-x0,y1-y0
    if min(w,h)<=0:
        raise ValueError(_t("The visible extent lies outside the common coverage."))
    if opts.get("report"):
        from .coverage import Coverage
        report=Coverage(opts,src_crs,crs,label,g)
        for y in range(y0,y1,TILE):
            for x in range(x0,x1,TILE):
                a=block(x,y,min(TILE,x1-x),min(TILE,y1-y))
                _,ok=model.classify(a)
                report.tile(x,y,np.isfinite(a).all(axis=2),ok)
                yield _t("Matches · row {0}/{1}").format(y - y0 + 1, h)
        detail=" | ".join(s.channel.label+("" if model.kind else f" [{l:g}, {u:g}]") for s,(l,u) in zip(samples,ranges))
        return report.result(f"{model.description()} | {detail} | {base.name} · {g.dx:g} × {g.dy:g} · {RESAMPLING[method]}",bool(view))
    tiled=gdal.GetDriverByName("MEM").Create("",w,h,1,gdal.GDT_Byte)
    if tiled is None:
        raise ValueError(_t("Insufficient memory. Reduce the visible extent."))
    tiled.SetGeoTransform(g.transform(x0,y0))
    tiled.SetProjection(crs.toWkt())
    out=tiled.GetRasterBand(1)
    total=0
    info=model.description()
    desc=" | ".join((s.channel.label+("" if model.kind else f" [{lo!r}, {hi!r}]")) for s,(lo,hi) in zip(samples,ranges))
    mode=RESAMPLING[method] if any(r.warped for r in readers) else _t("Original grid")
    desc+=f" | {info} | {mode} · {base.name} · {g.dx:.10g} × {g.dy:.10g}"
    ds=path=None
    layers=[]
    try:
        if opts.get("surface"):
            path,ds=dist_file(g,crs,x0,y0,w,h)
        for y in range(y0,y1,TILE):
            for x in range(x0,x1,TILE):
                tw,th=min(TILE,x1-x),min(TILE,y1-y)
                a=block(x,y,tw,th)
                d,ok=model.classify(a)
                if opts["omit"]:
                    omit=mask(area,crs,g,x,y,tw,th)
                    ok[omit]=False
                    d[omit]=np.nan
                total+=int(ok.sum())
                if out.WriteArray(ok.astype('uint8'),x-x0,y-y0)!=0:
                    raise ValueError(_t("Could not write the mask."))
                if ds is not None:
                    arr=np.where(np.isfinite(d),d,NODATA).astype('float32')
                    if ds.GetRasterBand(1).WriteArray(arr,x-x0,y-y0)!=0:
                        raise ValueError(_t("Could not write the distance."))
                yield _t("{0} · {1:,} matching cells").format(info, total)
        layer,total,kept=yield from polygonize(out,total,g,crs,label,opts["minimum"],desc,opts["omit"],bool(view),opts["context"])
        if ds is not None:
            ds.SetMetadataItem("CRITERIOS",desc)
            ds.FlushCache()
            ds=None
            dist=QgsRasterLayer(path,_t("Distance · ")+label+" · "+info)
            if not dist.isValid():
                raise ValueError(_t("Could not open the distance surface."))
            layers.append(dist)
            path=None
        if layer is not None:
            layers.append(layer)
        return layers,_t("Targets {0} · {1:,}/{2:,} cells · {3} · {4}").format(layer.featureCount() if layer else 0, kept, total, mode, info)
    finally:
        ds=None
        if path and os.path.exists(path):
            os.unlink(path)
