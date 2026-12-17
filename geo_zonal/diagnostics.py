"""Comparisons between areas and diagnostics within one area."""
from .i18n import translate as _t
import numpy as np
from .research import paired_rows,kmeans
from .populations import compare_gmm,subsample,density
from .plot import fmt


def signature(data,groups):
    available=[g for g in groups if all(s.stats["N"] for s in g)]
    if len(available)<2:
        raise ValueError(_t("Calculate at least two areas with data in every selected channel."))
    names=[g[0].zone for g in available]
    if data["ref"] not in names:
        raise ValueError(_t("The reference lacks data for a channel. Choose another area or use fewer channels."))
    med=np.array([[s.stats["Median"] for s in g] for g in available])
    sd=med.std(axis=0)
    good=(np.ptp(med,axis=0)>0)&(sd>0)
    z=np.divide(med-med.mean(0),sd,out=np.zeros_like(med),where=good)
    rows=[[name,min(s.stats["N"] for s in g),*m.tolist(),*a.tolist()]
          for name,g,m,a in zip(names,available,med,z)]
    info=_t("{0} areas · {1} incomplete areas omitted. Reference in orange.").format(len(names), len(groups) - len(names))
    if not good.all():
        info+=_t(" {0} channel(s) with no contrast.").format(int((~good).sum()))
    data.update(headers=[_t("Area"),_t("Minimum N"),*[_t("Median ")+k for k in data["labels"]],
                         *["Z "+k for k in data["labels"]]],rows=rows,names=names,z=z,info=info,
                detail=_t("Medians by area and channel. Equal area weights and population SD for Z scores. Constant channels receive zero."))


def separation(x,y):
    """Sorted samples. Orient AUC toward the larger value."""
    n,m=len(x),len(y)
    if not n or not m:
        return [None]*5
    a=float((y.searchsorted(x,"left")+y.searchsorted(x,"right")).mean()/(2*m))
    d=None
    if min(n,m)>1:
        pooled=np.sqrt((n*x.var()+m*y.var())/(n+m-2))
        if pooled>0:
            d=float((x.mean()-y.mean())/pooled)
    limits=(min(x[0],y[0]),max(x[-1],y[-1]))
    p=np.histogram(x,bins=32,range=limits)[0]/n
    q=np.histogram(y,bins=32,range=limits)[0]/m
    overlap=float(100*np.minimum(p,q).sum())
    bc=float(np.sqrt(p*q).sum())
    return [max(a,1-a),"A" if a>.5 else "B" if a<.5 else _t("Tie"),d,overlap,
            float(-np.log(min(1.,bc))) if bc else "∞"]


def auc_reading(row):
    channel,auc,side=row[:3]
    if side==_t("Tie"):
        return _t("{0} · AUC 0.5. Neither area tends to have higher values.").format(channel)
    if auc==1:
        return _t("{0} · Every value in area {1} exceeds all values in the other area (AUC 1).").format(channel, side)
    if auc>=.995:
        frequency=_t("more than 99")
    elif auc<.505:
        frequency=_t("just over 50")
    else:
        frequency=_t("about ")+str(round(100*auc))
    return (_t("{0} · AUC {1}. In {2} out of 100 pairs, the higher value comes from area {3}. Ties count half.").format(channel, fmt(auc, 5), frequency, side))

def discrimination(data,groups,a,b):
    if b is None or a==b:
        raise ValueError(_t("Choose two different areas to compare."))
    second=groups[b][0].zone
    data["title"]+=" × "+second
    rows=[]
    for label,x,y in zip(data["labels"],groups[a],groups[b]):
        yield _t("Comparing ")+label
        result=separation(x.v[x.active],y.v[y.active])
        rows.append([label,*result,x.stats["N"],y.stats["N"],x.stats["Median"],y.stats["Median"]])
    rows.sort(key=lambda r:r[1] or 0,reverse=True)
    if rows[0][1] is None:
        raise ValueError(_t("No channel has data in both areas."))
    data.update(rows=rows,headers=[_t("Channel"),"AUC",_t("Usually higher in"),_t("Cohen’s d (A − B)"),
                _t("Overlap (%)"),_t("Bhattacharyya distance"),"N A","N B",_t("Median A"),_t("Median B")],
                info=auc_reading(rows[0]),
                detail=_t("A = {0}, B = {1}. Oriented AUC, ties count 0.5. Pooled SD for d. Histograms share 32 bins.").format(data['ref'], second))


def correlation(data,block,method):
    from scipy.stats import kendalltau,rankdata
    x=block.values
    n,p=x.shape
    if p<2 or n<2:
        raise ValueError(_t("Select at least two channels with at least two shared readings."))
    ok=np.flatnonzero(np.ptp(x,axis=0)>0)
    if len(ok)<2:
        raise ValueError(_t("Two channels must vary within the same area."))
    matrix=np.full((p,p),np.nan)
    if method=="Kendall":
        for pos,j in enumerate(ok):
            matrix[j,j]=1.
            for h in ok[:pos]:
                yield f"Kendall · {j+1} × {h+1}"
                matrix[j,h]=matrix[h,j]=kendalltau(x[:,j],x[:,h],variant="b")[0]
    else:
        vals=x[:,ok]
        if method=="Spearman":
            vals=rankdata(vals,axis=0,method="average")
        matrix[np.ix_(ok,ok)]=np.corrcoef(vals.T)
    labels=data["labels"]
    rows=[[key,*[float(v) if np.isfinite(v) else None for v in line]] for key,line in zip(labels,matrix)]
    data["title"]+=" · "+method
    legend=_t("Red indicates that channels rise together. Blue indicates opposite directions.")
    if p>len(ok):
        legend+=_t(" Gray indicates constant channels ({0}).").format(p - len(ok))
    data.update(rows=rows,headers=[_t("Channel"),*labels],cor=matrix,names=labels,
                info=_t("{0:,} complete readings · {1}").format(n, legend),
                detail=_t("{0}, {1} readings shared by all channels. Constant channels are blank.").format(method, n))


def agreement(one,two):
    """Adjusted Rand index and disagreement after matching cluster labels."""
    from scipy.optimize import linear_sum_assignment
    _,a=np.unique(one,return_inverse=True)
    _,b=np.unique(two,return_inverse=True)
    table=np.zeros((int(a.max()+1),int(b.max()+1)),dtype=float)
    np.add.at(table,(a,b),1)
    i,j=linear_sum_assignment(-table)
    changed=len(a)-int(table[i,j].sum())
    def pairs(x):
        return (x*(x-1)).sum()/2
    left,right=pairs(table.sum(0)),pairs(table.sum(1))
    expected=left*right/max(1,len(a)*(len(a)-1)/2)
    maximum=(left+right)/2
    ari=(pairs(table)-expected)/(maximum-expected) if maximum>expected else 1.
    return [100*changed/len(a),changed,float(ari)]


def sensitivity(data,block,k):
    if len(data["labels"])<2:
        raise ValueError(_t("Use at least two channels to test removing one."))
    full=yield from kmeans(block.values,k)
    rows=[]
    for j,label in enumerate(data["labels"]):
        yield _t("Rebuilding groups without ")+label
        try:
            reduced=yield from kmeans(np.delete(block.values,j,axis=1),k)
            rows.append([label,*agreement(full,reduced),"OK"])
        except ValueError as exc:
            rows.append([label,None,None,None,str(exc)])
    rows.sort(key=lambda r:-1 if r[1] is None else r[1],reverse=True)
    valid=sum(r[1] is not None for r in rows)
    message=_t("No grouping succeeded after removing a channel.") if not valid else (
        _t("Largest change without {0} ({1}%).").format(rows[0][0], fmt(rows[0][1], 4)) if rows[0][1] else _t("No change in successful tests."))
    if 0<valid<len(rows):
        message+=_t(" See the table for unsuccessful tests.")
    data.update(headers=[_t("Removed channel"),_t("Changed (%)"),_t("Changed N"),_t("Adjusted Rand index"),_t("Fit status")],
                rows=rows,info=_t("{0:,} readings · {1} fixed groups · {2}").format(len(block), k, message),
                detail=_t("Standardized K-means, K={0}, up to 50,000 readings for fitting, seed 42. Same {1} rows. Groups aligned for maximum agreement.").format(k, len(block)))


def neighbors(xy,labels):
    from scipy.spatial import cKDTree
    # Exclude the point itself even when coordinates are duplicated.
    n=len(xy)
    _,ix=cKDTree(xy).query(xy,k=5)
    near=np.where(ix[:,:4]==np.arange(n)[:,None],ix[:,4:5],ix[:,:4])
    seen=float((labels[:,None]==labels[near]).mean())
    counts=np.unique(labels,return_counts=True)[1].astype(float)
    expected=float((counts*(counts-1)).sum()/(n*(n-1)))
    return 100*seen,100*expected


def heterogeneity(data,groups,shapes,src):
    from scipy.signal import find_peaks
    from .point_search import metric_crs
    from .raster_search import transform
    stats=[]
    for i,g in enumerate(groups,1):
        name=g[0].zone
        yield _t("Area {0}/{1} · {2}").format(i, len(groups), name)
        block=yield from paired_rows(g,shapes[name],src,False)
        n=len(block)
        row=[name,None,n,min(n,2500),None,None,None,None,None,""]
        spread=None
        if n<max(20,2*(len(g)+1)):
            row[-1]=_t("Too few complete readings")
        else:
            q1,q3=np.percentile(block.values,[25,75],axis=0)
            spread=q3-q1
            ix=subsample(n,2500)
            values=block.values[ix]
            peaks=[]
            for v,key in zip(values.T,data["labels"]):
                if np.ptp(v)>0:
                    try:
                        _,pdf,_,_=density(v[:,None],1)
                        if len(find_peaks(pdf,prominence=.15*pdf.max())[0])>=2:
                            peaks.append(key)
                    except ValueError:
                        row[-1]+=_t("KDE unavailable for ")+key+". "
            row[4]=", ".join(peaks) or "—"
            try:
                fitted=yield from compare_gmm(values,2,evaluate=False)
                row[5]=fitted["k"]
                row[6]=fitted["models"][0][3]-fitted["models"][1][3]
                labels=fitted["classes"]
                if len(np.unique(labels))==2:
                    xy=block.xy[ix]
                    metric=metric_crs(src,shapes[name])
                    if block.crs!=metric:
                        tr=transform(block.crs,metric)
                        pts=[tr.transform(float(x),float(y)) for x,y in xy]
                        xy=np.array([[pt.x(),pt.y()] for pt in pts])
                    row[7:9]=neighbors(xy,labels)
            except (ValueError,np.linalg.LinAlgError) as exc:
                row[-1]+=str(exc)
        stats.append((row,spread))
    good=[s for _,s in stats if s is not None]
    if good:
        scale=np.mean(good,axis=0)
        mask=scale>0
        for row,s in stats:
            if s is not None:
                row[1]=float(np.mean(s[mask]/scale[mask])) if mask.any() else 0.
    rows=sorted([r for r,_ in stats],key=lambda r:-1 if r[1] is None else r[1],reverse=True)
    data.update(headers=[_t("Area"),_t("Relative spread"),_t("Complete N"),_t("Screening N"),_t("Channels with ≥2 peaks"),
                         _t("Groups (1 or 2)"),"BIC 1 − BIC 2",_t("Same-group neighbors (%)"),_t("Chance (%)"),_t("Note")],
                rows=rows,info=_t("{0} of {1} areas assessed · double-click a table row to explore its groups.").format(len(good), len(rows)),
                detail=_t("IQR relative to the mean IQR for each channel. Up to 2,500 readings per area, seed 42. Scott KDE with peak prominence ≥15% of maximum height. BIC for 1 and 2 components. Four nearest neighbors in a metric projection."))


def diagnostic(panel,data,keys,idx,k):
    mode=data["mode"]
    groups=list(zip(*(panel.results[key] for key in keys)))
    if mode==11:
        signature(data,groups)
    elif mode==12:
        yield from discrimination(data,groups,idx,panel.other_zone.currentData())
    elif mode in (13,14):
        block=yield from paired_rows(groups[idx],panel.shapes[data["ref"]],panel.src_crs,False)
        if not len(block):
            raise ValueError(_t("The selected channels have no common readings."))
        if mode==13:
            yield from correlation(data,block,panel.corr_type.currentText())
        else:
            yield from sensitivity(data,block,k)
    else:
        yield from heterogeneity(data,groups,panel.shapes,panel.src_crs)
    if mode in (12,14,15) and len(data["rows"])>40:
        data["info"]+=_t(" Plot limited to the first 40 rows.")
    if mode>=13:
        data["detail"]+=_t(" Coarsest grid with nearest-neighbor sampling.") if groups[0][0].channel.raster else _t(" Matched by feature and position.")
    data["method"]=panel.description+" | "+data["title"]+" | "+" / ".join(keys)+" | "+data["detail"]
    return data
