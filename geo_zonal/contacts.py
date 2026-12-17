"""Distance bands and segment contrasts for a perimeter or shared boundary."""
from .i18n import translate as _t
import math
import numpy as np
from qgis.core import (QgsGeometry,QgsFeature,QgsVectorLayer,QgsLineSymbol,
    QgsCategorizedSymbolRenderer,QgsRendererCategory)
from qgis.PyQt.QtCore import QMetaType
from .point_search import pointkey,metric_crs,field
from .spatial import project,Grid,raster_samples,point_samples
from .research import native_rows

PROFILE=[_t("Side"),_t("From (m)"),_t("To (m)"),"N",_t("Mean"),"Q1",_t("Median"),"Q3",_t("SD")]
SUMMARY=[_t("Segment"),_t("Part"),_t("Start (m)"),_t("End (m)"),_t("Inside N"),_t("Outside N"),_t("Inside median"),_t("Outside median"),
         _t("Δ in − out"),_t("Inside edge"),_t("Outside edge")]
COLORS=["#979fa7","#195191","#5395c5","#aacfe6","#f2efe5","#f5af88","#dc5d40","#a91d32"]

def geometry(line):
    import shapely as sh
    g=QgsGeometry()
    g.fromWkb(sh.to_wkb(line))
    return g

def split_lines(lines,length,count):
    """Split by cumulative distance while retaining all original vertices."""
    import shapely as sh
    parts=[]
    for line in lines:
        if line.length<=0:
            continue
        parts.append(line)
    if not parts:
        raise ValueError(_t("The areas do not share a line. Check the boundary topology."))
    if length<=0:
        return [sh.MultiLineString(parts)],[1],np.array([0.,sum(a.length for a in parts)])
    size=sum(math.ceil(part.length/length) for part in parts)
    if size>10000 or size*2*count>120000:
        raise ValueError(_t("Grid too large. Increase segment length or reduce the number of bands per side."))
    segments,parts_ids,dist=[],[],[0.]
    for num,line in enumerate(parts,1):
        xy=sh.get_coordinates(line)
        cum=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
        cuts=np.r_[np.arange(0,cum[-1],length),cum[-1]]
        ends=np.column_stack([np.interp(cuts,cum,v) for v in xy.T])
        for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
            mid=xy[cum.searchsorted(a,side="right"):cum.searchsorted(b,side="left")]
            if b-a<=0:
                continue
            segments.append(sh.LineString(np.vstack([ends[j],mid,ends[j+1]])))
            parts_ids.append(num)
            dist.append(dist[-1]+b-a)
    return segments,parts_ids,np.array(dist)

def boundaries(shape,neighbor,src,metric):
    import shapely as sh
    def convert(g):
        return sh.force_2d(sh.from_wkb(bytes(g.asWkb())))
    poly=convert(project(shape,src,metric))
    if neighbor is None:
        return poly,None,list(sh.get_parts(sh.boundary(poly)))
    # Intersect in the original CRS before reprojecting lines with different vertices.
    a,b=convert(shape),convert(neighbor)
    if sh.relate_pattern(a,b,"T********"):
        raise ValueError(_t("The areas overlap. Check topology before comparing the boundary."))
    shared=sh.line_merge(sh.intersection(sh.boundary(a),sh.boundary(b)))
    parts=[convert(project(geometry(line),src,metric)) for line in sh.get_parts(shared) if line.length>0]
    return poly,convert(project(neighbor,src,metric)),parts

def profile(values,bins,count,width,minimum):
    result=[]
    for j in range(-count,count):
        a=values[bins==j]
        stats=[None]*5
        if len(a)>=minimum:
            stats=[float(a.mean()),*np.percentile(a,[25,50,75]).tolist(),float(a.std())]
        result.append([_t("Outside") if j<0 else _t("Inside"),j*width,(j+1)*width,len(a),*stats])
    return result

def difference(a,b):
    return None if a is None or b is None else a-b

def contacts(sample,shape,src,width,count,length=0,minimum=1,neighbor=None,other=None):
    import shapely as sh
    if not hasattr(sh,"from_wkb"):
        raise ImportError(_t("Shapely 2 or later is required."))
    c=sample.channel
    metric=metric_crs(src,shape)
    poly,outside,lines=boundaries(shape,neighbor,src,metric)
    segments,part_ids,dist=split_lines(lines,length,count)
    tree=sh.STRtree(segments)
    radius=width*count
    edge=sh.MultiLineString(lines)
    region=sh.buffer(edge,radius*1.02,quad_segs=16)
    region_src=project(geometry(region),metric,c.crs)
    if c.layer.crs()!=c.crs or (c.raster and Grid.read(c.layer)!=c.grid):
        raise ValueError(_t("The grid or CRS changed. Recalculate the analysis."))
    collect=raster_samples if c.raster else point_samples
    sampled=(yield from collect(sample.zone,[c],region_src))[0]
    row=native_rows(sampled,False)
    if not len(row):
        raise ValueError(_t("No valid readings near the boundary."))
    refs=[sample] if other is None else [sample,other]
    if c.raster:
        excluded=np.concatenate([s.ids[~s.active] for s in refs])
        active=~np.isin(row.ids,excluded)
    else:
        excluded={pointkey(s,i) for s in refs for i in np.flatnonzero(~s.active)}
        active=np.array([pointkey(sampled,i) not in excluded for i in range(len(row))])
    if c.crs!=metric:
        from .raster_search import transform
        tr=transform(c.crs,metric)
    d=np.empty(len(row))
    seg=np.empty(len(row),int)
    sh.prepare(poly)
    if outside is not None:
        sh.prepare(outside)
    for i in range(0,len(row),10000):
        xy=row.xy[i:i+10000]
        if c.crs!=metric:
            points=[tr.transform(float(x),float(y)) for x,y in xy]
            xy=[(p.x(),p.y()) for p in points]
        pts=sh.points(xy)
        # Break exact ties by lowest index. Never count a reading in two segments.
        pairs,distances=tree.query_nearest(pts,return_distance=True,all_matches=True)
        ids=np.full(len(pts),len(segments),int)
        np.minimum.at(ids,pairs[0],pairs[1])
        dst=np.full(len(pts),np.inf)
        dst[pairs[0]]=distances
        inside=sh.intersects(poly,pts)
        if outside is not None:
            dst[~(inside|sh.intersects(outside,pts))]=np.inf
        dst[~inside]*=-1
        seg[i:i+len(pts)]=ids
        d[i:i+len(pts)]=dst
        yield _t("Distance to boundary · {0:,}/{1:,}").format(i + len(pts), len(row))
    keep=active&(np.abs(d)<=radius)
    if not keep.any():
        raise ValueError(_t("No valid readings in the bands. Increase their width."))
    ix=np.flatnonzero(keep)
    ix=ix[np.argsort(seg[ix],kind="stable")]
    edges=seg[ix].searchsorted(np.arange(len(segments)+1))
    values=row.values[ix,0]
    d=d[ix]
    bins=np.minimum(np.floor(np.abs(d)/width).astype(int),count-1)
    bins=np.where(d<0,-1-bins,bins)
    profiles=[]
    summary=[]
    for j,(a,b) in enumerate(zip(edges,edges[1:])):
        sub=values[a:b]
        indices=bins[a:b]
        rows=profile(sub,indices,count,width,minimum)
        profiles.append(rows)
        inner,outer=sub[indices>=0],sub[indices<0]
        mi,mo=[float(np.median(v)) if len(v)>=minimum else None for v in (inner,outer)]
        bi=difference(rows[count][6],rows[-1][6]) if count>1 else None
        bo=difference(rows[count-1][6],rows[0][6]) if count>1 else None
        summary.append([j+1,part_ids[j],float(dist[j]),float(dist[j+1]),len(inner),len(outer),
                        mi,mo,difference(mi,mo),bi,bo])
        if j%50==0:
            yield _t("Summarizing segment {0}/{1}").format(j + 1, len(segments))
    return dict(profiles=profiles,summary=summary,segments=segments,dist=dist,metric=metric,
                profile=profile(values,bins,count,width,minimum),width=width,count=count,
                minimum=minimum,segmented=length>0,nread=len(values))

def contrast_color(delta,limit):
    if delta is None:
        return 0
    if limit<=0 or delta==0:
        return 4
    return 4+int(np.sign(delta))*(1+int(abs(delta)>=limit/3)+int(abs(delta)>=2*limit/3))

def contrast_layer(data):
    out=QgsVectorLayer("MultiLineString",_t("Contrast · ")+data["ref"]+" · "+data["labels"][0],"memory")
    out.setCrs(data["metric"])
    ty=QMetaType.Type
    keys=["trecho","parte","inicio_m","fim_m","n_int","n_ext","med_int","med_ext","delta","borda_int","borda_ext","classe"]
    provider=out.dataProvider()
    if not provider.addAttributes([field(v,ty.Int if j in (0,1,4,5,11) else ty.Double) for j,v in enumerate(keys)]):
        raise ValueError(_t("Could not create segment fields."))
    out.updateFields()
    for j,label in enumerate(SUMMARY):
        out.setFieldAlias(j,label)
    limit=max((abs(r[8]) for r in data["summary"] if r[8] is not None),default=0)
    batch=[]
    for j,(line,record) in enumerate(zip(data["segments"],data["summary"])):
        g=geometry(line)
        g.convertToMultiType()
        f=QgsFeature(out.fields())
        f.setGeometry(g)
        f.setAttributes([*record,contrast_color(record[8],limit)])
        batch.append(f)
        if len(batch)==500 or j==len(data["segments"])-1:
            if not provider.addFeatures(batch)[0]:
                raise ValueError(_t("Could not create segments."))
            batch=[]
            yield _t("Creating lines · {0} segments").format(j + 1)
    legend=[_t("Insufficient data"),_t("Higher outside · high"),_t("Higher outside · medium"),_t("Higher outside · low"),_t("Equal medians"),
            _t("Higher inside · low"),_t("Higher inside · medium"),_t("Higher inside · high")]
    cats=[QgsRendererCategory(i,QgsLineSymbol.createSimple({"line_color":color,"line_width":"0.95"}),legend[i])
          for i,color in enumerate(COLORS)]
    out.setRenderer(QgsCategorizedSymbolRenderer("classe",cats))
    out.updateExtents()
    return out
