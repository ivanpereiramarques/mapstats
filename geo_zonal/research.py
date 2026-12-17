"""Exploratory analyses with a location attached to each row of values."""
from .i18n import translate as _t, ENGLISH
from dataclasses import dataclass
import numpy as np
from qgis.core import (QgsGeometry,QgsFeature,QgsVectorLayer,QgsPointXY,QgsMarkerSymbol,
    QgsCategorizedSymbolRenderer,QgsRendererCategory)
from qgis.PyQt.QtCore import QMetaType
from .spatial import project,mask,tiles,shape_layer,TILE
from .raster_search import Sampler,choose,grid_window
from .point_search import field

COLORS=["#197e79","#cb5747","#3061ac","#9265ab","#ce8515","#628242",
        "#bf5180","#32616c","#796046","#5842a0","#45a6a0","#b28e68"]

@dataclass
class Rows:
    zone:str
    crs:object
    xy:object
    ids:object
    values:object
    raster:bool
    grid:object=None
    classes:object=None
    probs:object=None
    color:str="#16746b"

    def __len__(self):
        return len(self.xy)

def native_rows(s,visible=True):
    ix=s.state==0 if visible else s.active
    c=s.channel
    ids=s.ids[ix]
    if c.raster:
        g=c.grid
        r,k=np.divmod(ids,g.nx)
        xy=np.column_stack([g.left+(k+.5)*g.dx,g.top-(r+.5)*g.dy])
    else:
        xy=np.column_stack([s.xs[ix],s.ys[ix]])
    return Rows(s.zone,c.crs,xy,ids,s.v[ix,None],c.raster,c.grid)

def paired_rows(samples,shape,src,visible):
    c=samples[0].channel
    name=samples[0].zone
    if len(samples)==1:
        return native_rows(samples[0],visible)
    if any(s.channel.raster!=c.raster or (not c.raster and c.layer.id()!=s.channel.layer.id()) for s in samples):
        raise ValueError(_t("Use rasters only or fields from a single point layer. Row order cannot establish a match across sources."))
    if not c.raster:
        # Match by FID and position. A counter distinguishes coincident parts.
        maps=[]
        for s in samples:
            counts={}
            vals={}
            for i in range(len(s.v)):
                key=(int(s.ids[i]),float(s.xs[i]),float(s.ys[i]))
                j=counts.get(key,0)
                counts[key]=j+1
                if s.state[i]==0 or (not visible and s.active[i]):
                    vals[(*key,j)]=s.v[i]
                if i%25000==0:
                    yield _t("{0} · matching {1} by feature and position…").format(name, s.channel.key)
            maps.append(vals)
        keys=sorted(set(maps[0]).intersection(*maps[1:]))
        xy=np.array([key[1:3] for key in keys],float).reshape(-1,2)
        values=np.array([[v[key] for v in maps] for key in keys],float).reshape(-1,len(samples))
        return Rows(name,c.crs,xy,np.array([key[0] for key in keys],dtype=np.int64),values,False)
    channels=[s.channel for s in samples]
    base=choose(channels)
    g=grid_window(channels,base,0)
    readers=[Sampler(s,g,base.crs,0) for s in samples]
    if visible:
        for reader,s in zip(readers,samples):
            reader.excluded=s.ids[s.state!=0]
    geo=project(shape,src,base.crs)
    ds=shape_layer(geo,base.crs)
    ids,blocks=[],[]
    for y,x in tiles(geo,g):
        w,h=min(TILE,g.nx-x),min(TILE,g.ny-y)
        inside=mask(ds,base.crs,g,x,y,w,h)
        if inside.any():
            block=np.stack([rd.get(x,y,w,h) for rd in readers],axis=2)
            valid=inside&np.isfinite(block).all(axis=2)
            r,k=np.nonzero(valid)
            ids.append((r+y)*g.nx+k+x)
            blocks.append(block[valid])
        yield _t("{0} · common grid, row {1}").format(name, y + 1)
    a=np.concatenate(ids) if ids else np.empty(0,dtype=np.int64)
    v=np.concatenate(blocks) if blocks else np.empty((0,len(readers)))
    r,k=np.divmod(a,g.nx)
    xy=np.column_stack((g.left+(k+.5)*g.dx,g.top-(r+.5)*g.dy))
    return Rows(name,base.crs,xy,a,v,True,g)

def make_layer(rows,selection,labels,name):
    first=rows[0]
    out=QgsVectorLayer("Point",name,"memory")
    out.setCrs(first.crs)
    provider=out.dataProvider()
    typ=QMetaType.Type
    props=[("area",typ.QString),("local",typ.QString),("grupo",typ.Int)]
    props.extend((f"v{i+1}",typ.Double) for i in range(len(labels)))
    if first.probs is not None:
        props.append(("p_max",typ.Double))
        props.extend((f"p_{j+1}",typ.Double) for j in range(first.probs.shape[1]))
    if not provider.addAttributes([field(k,t) for k,t in props]):
        raise ValueError(_t("Could not create the fields."))
    out.updateFields()
    for i,alias in enumerate(['Area', 'Location', 'Group']):
        out.setFieldAlias(i,_t(alias))
    for i,title in enumerate(labels,3):
        out.setFieldAlias(i,title)
        out.setCustomProperty(f"GeoZonal/v{i-2}",title)
    classes=set()
    batch=[]
    total=0
    for row,sel in zip(rows,selection):
        if row.crs!=first.crs:
            raise ValueError(_t("The selected data use different CRSs."))
        for ix in np.flatnonzero(sel):
            f=QgsFeature(out.fields())
            x,y=row.xy[ix]
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(float(x),float(y))))
            idx=int(row.ids[ix])
            if row.raster:
                r,c=divmod(idx,row.grid.nx)
                local=f"R{r+1} C{c+1}" if ENGLISH else f"L{r+1} C{c+1}"
            else:
                local=f"FID {idx}"
            group=0 if row.classes is None else int(row.classes[ix])
            classes.add(group)
            attrs=[row.zone,local,group,*row.values[ix].tolist()]
            if row.probs is not None:
                attrs.extend([float(row.probs[ix].max()),*row.probs[ix].tolist()])
            f.setAttributes(attrs)
            batch.append(f)
            total+=1
            if len(batch)==3000:
                if not provider.addFeatures(batch)[0]:
                    raise ValueError(_t("Could not write the points."))
                batch=[]
                yield _t("Creating {0:,} points…").format(total)
    if batch and not provider.addFeatures(batch)[0]:
        raise ValueError(_t("Could not write the points."))
    if not total:
        raise ValueError(_t("The selection is empty."))
    def symbol(color):
        return QgsMarkerSymbol.createSimple(dict(name="circle",color=color,outline_style="no",size="1.8"))
    if first.classes is not None:
        cats=[QgsRendererCategory(j,symbol(COLORS[j-1]),_t("Group {0}").format(j)) for j in sorted(classes)]
        out.setRenderer(QgsCategorizedSymbolRenderer("grupo",cats))
    else:
        cats=[QgsRendererCategory(d.zone,symbol(d.color),d.zone) for d in rows]
        out.setRenderer(QgsCategorizedSymbolRenderer("area",cats))
    out.updateExtents()
    return out

def profiles(results,keys,ref):
    # Give each area equal weight when selecting the scale for a channel.
    groups=list(zip(*(results[key] for key in keys)))
    valid=[g for g in groups if all(s.stats['N']>0 for s in g)]
    titles=[g[0].zone for g in valid]
    if len(valid)<2:
        raise ValueError(_t("Two areas with data in every channel are required."))
    if ref is not None and ref not in titles:
        raise ValueError(_t("The reference needs data in every selected channel."))
    percentiles=("P10","Q1","Median","Q3","P90")
    features=np.array([[[s.stats[p] for p in percentiles] for s in g] for g in valid])
    mu=features.mean(axis=(0,2))
    sd=features.std(axis=(0,2))
    varying=(np.ptp(features,axis=(0,2))>0)&(sd>0)
    if not varying.any():
        raise ValueError(_t("All area profiles are identical and constant."))
    from scipy.spatial.distance import pdist,squareform
    from scipy.cluster.hierarchy import linkage
    z=((features[:,varying,:]-mu[varying,None])/sd[varying,None]).reshape(len(valid),-1)
    pairs=pdist(z)/np.sqrt(z.shape[1])
    distances=squareform(pairs)
    sim=100/(1+distances)
    tree=linkage(pairs,method="average")
    i=titles.index(ref) if ref is not None else 0
    table=[[titles[j],float(sim[i,j]),float(distances[i,j]),min(s.stats['N'] for s in valid[j])]
           for j in np.argsort(distances[i],kind="stable")]
    return dict(names=titles,sim=sim,tree=tree,ranking=table,omitted=len(groups)-len(valid),
                channels=[key for key,v in zip(keys,varying) if v])

def kmeans(values,k):
    # Fit on a reproducible sample and assign groups to all rows.
    n=len(values)
    if n<k:
        raise ValueError(_t("There are fewer complete readings than groups."))
    sd=values.std(axis=0)
    good=(np.ptp(values,axis=0)>0)&(sd>0)
    if not good.any():
        raise ValueError(_t("All channels are constant in this area."))
    z=(values[:,good]-values[:,good].mean(axis=0))/sd[good]
    rng=np.random.default_rng(42)
    train=z if n<=50000 else z[rng.choice(n,50000,replace=False)]
    if len(np.unique(train,axis=0))<k:
        raise ValueError(_t("Too few distinct values for this many groups."))
    def distances(x,c):
        return np.column_stack([np.sum((x-v)**2,axis=1) for v in c])
    best=None
    for restart in range(5):
        centers=[train[rng.integers(len(train))]]
        nearest=np.full(len(train),np.inf)
        while len(centers)<k:
            nearest=np.minimum(nearest,np.sum((train-centers[-1])**2,axis=1))
            centers.append(train[rng.choice(len(train),p=nearest/nearest.sum())])
        centers=np.array(centers)
        for step in range(60):
            dist=distances(train,centers)
            idx=dist.argmin(1)
            updated=np.array([train[idx==j].mean(0) if (idx==j).any() else train[dist.min(1).argmax()] for j in range(k)])
            if np.allclose(updated,centers,rtol=0,atol=1e-7):
                break
            centers=updated
            if step%4==0:
                yield _t("K-means · start {0}/5, iteration {1}").format(restart + 1, step + 1)
        err=distances(train,centers).min(1).sum()
        if best is None or err<best[0]:
            best=err,centers
    centers=best[1]
    centers=centers[np.argsort(centers[:,0],kind="stable")]
    assigned=np.empty(n,np.int32)
    for j in range(0,n,20000):
        assigned[j:j+20000]=distances(z[j:j+20000],centers).argmin(1)+1
        yield _t("Assigning groups · {0:,}/{1:,}").format(min(n, j + 20000), n)
    if len(np.unique(assigned))!=k:
        raise ValueError(_t("A group is empty. Try fewer groups."))
    return assigned

