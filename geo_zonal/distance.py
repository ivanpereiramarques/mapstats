"""Distances in channel space. Use only complete vectors for fitting."""
from .i18n import translate as _t
import numpy as np

METHODS=[_t("Channel ranges"),_t("Standardized Euclidean"),"Mahalanobis"]

class Model:
    def __init__(self,kind,ranges,train=None,weights=None,percentile=95,cut=None):
        self.kind=kind
        self.ranges=np.asarray(ranges,float)
        self.regularized=False
        if not kind:
            a,b=self.ranges.T
            if not np.isfinite(self.ranges).all() or (a>b).any():
                raise ValueError(_t("Review lower and upper bounds."))
            self.center=a/2+b/2
            self.scale=(b-a)/2
            self.cut=1.
            self.n=0
            return
        x=np.asarray(train,float)
        if x.ndim!=2 or len(x)<2 or not np.isfinite(x).all():
            raise ValueError(_t("Select a reference with more complete observations."))
        self.n,p=x.shape
        if kind==2 and self.n<=p:
            raise ValueError(_t("Mahalanobis requires more than {0} complete observations. Expand the area or use fewer channels.").format(p))
        w=np.ones(self.n) if weights is None else np.asarray(weights,float)
        w=w/w.sum()
        self.center=w@x
        v=x-self.center
        self.scale=np.sqrt(w@(v*v))
        zero=self.scale<=np.finfo(float).eps*np.maximum(np.abs(self.center),1)
        if zero.any():
            raise ValueError(_t("Constant channel in the reference. Deselect the indicated rows ")+
                             ", ".join(str(i+1) for i in np.flatnonzero(zero))+_t(" or expand the area."))
        if kind==2:
            z=v/self.scale
            eig,vec=np.linalg.eigh((z.T*w)@z)
            floor=max(eig)*1e-6
            self.regularized=bool((eig<floor).any())
            self.transform=vec/np.sqrt(np.maximum(eig,floor))
        distances=self.predict(x)
        if cut is not None:
            self.cut=float(cut)
        elif weights is None:
            self.cut=float(np.percentile(distances,percentile))
        else:
            ix=np.argsort(distances)
            self.cut=float(np.interp(percentile/100,np.cumsum(w[ix])-w[ix]/2,distances[ix]))
        if not np.isfinite(self.cut) or self.cut<0:
            raise ValueError(_t("The distance threshold must be finite and nonnegative."))

    def predict(self,values):
        x=np.asarray(values,float)
        if self.kind==0:
            a,b=self.ranges.T
            scale=np.where(self.scale>0,self.scale,1.)
            z=np.abs((x-self.center)/scale)
            outside=(x<a)|(x>b)
            return np.max(np.where(outside,np.maximum(1+1e-10,z+(self.scale==0)),np.minimum(1,z)),axis=-1)
        z=(x-self.center)/self.scale
        if self.kind==2:
            z=z@self.transform
        return np.linalg.norm(z,axis=-1)

    def classify(self,x):
        d=self.predict(x)
        ok=np.isfinite(d)&(d<=self.cut)
        if self.kind==0:
            a,b=self.ranges.T
            ok=np.all((x>=a)&(x<=b),axis=-1)
        return d,ok

    def description(self):
        if not self.kind:
            return METHODS[0]
        extra=_t(" · regularization 10⁻⁶") if self.regularized else ""
        return f"{METHODS[self.kind]} · n = {self.n} · d ≤ {self.cut:.8g}"+extra

def decluster(xy,step):
    if step<=0:
        return None
    occupied,inv,n=np.unique(np.floor(np.asarray(xy)/step),axis=0,return_inverse=True,return_counts=True)
    return 1.0/n[inv.reshape(-1)]
