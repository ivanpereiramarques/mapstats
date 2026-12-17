"""Exploratory statistics implemented without scikit-learn."""
from .i18n import translate as _t
import numpy as np

def standardized(values):
    x=np.asarray(values,dtype=float)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError(_t("Use complete, finite readings."))
    sd=x.std(axis=0)
    valid=(sd>0)&(np.ptp(x,axis=0)>0)
    if not valid.any():
        raise ValueError(_t("All channels are constant in this area."))
    return (x[:,valid]-x[:,valid].mean(axis=0))/sd[valid],valid

def pca(values):
    z,valid=standardized(values)
    if z.shape[1]<2 or len(z)<3:
        raise ValueError(_t("PCA requires two varying variables and at least three complete observations."))
    eig,vec=np.linalg.eigh((z.T@z)/len(z))
    eig=np.maximum(eig[::-1],0)
    vec=vec[:,::-1]
    # Keep axis directions reproducible across BLAS implementations.
    vec*=np.sign(vec[np.argmax(np.abs(vec),axis=0),np.arange(len(eig))])
    weights=np.zeros((values.shape[1],len(eig)))
    weights[valid]=vec
    return z@vec,100*eig/eig.sum(),weights

def subsample(n,limit):
    return np.arange(n) if n<=limit else np.random.default_rng(42).choice(n,limit,replace=False)

def silhouette(z,groups):
    """Euclidean distance. Singleton groups have a silhouette of zero."""
    ix=subsample(len(z),2000)
    x=z[ix]
    labels,inverse,counts=np.unique(groups[ix],return_inverse=True,return_counts=True)
    if len(labels)<2 or len(labels)>=len(x) or len(labels)!=len(np.unique(groups)):
        return None,len(x)
    score=[]
    for start in range(0,len(x),200):
        part=x[start:start+200]
        c=inverse[start:start+len(part)]
        d=np.sqrt(np.maximum(0,(part*part).sum(1)[:,None]+(x*x).sum(1)-2*part@x.T))
        rows=np.arange(len(part))
        d[rows,start+rows]=0
        avg=np.stack([d[:,inverse==j].mean(axis=1) for j in range(len(labels))],axis=1)
        a=avg[rows,c]*counts[c]/np.maximum(1,counts[c]-1)
        avg[rows,c]=np.inf
        b=avg.min(axis=1)
        bottom=np.maximum(a,b)
        score.append(np.divide(b-a,bottom,out=np.zeros(len(a)),where=(counts[c]>1)&(bottom>0)))
        yield _t("Silhouette · {0} of {1} readings").format(start + len(part), len(x))
    return float(np.mean(np.concatenate(score))),len(x)

def posterior(x,model):
    weights,centers,covs=model
    logp=np.empty((len(x),len(weights)))
    for j,(p,mu,cov) in enumerate(zip(weights,centers,covs)):
        L=np.linalg.cholesky(cov)
        y=(x-mu)@np.linalg.inv(L).T
        logp[:,j]=np.log(p)-np.log(L.diagonal()).sum()-.5*(len(mu)*np.log(2*np.pi)+(y*y).sum(1))
    peak=logp.max(axis=1)
    r=np.exp(logp-peak[:,None])
    total=r.sum(axis=1)
    return float(np.sum(peak+np.log(total))),r/total[:,None]

def maximize(x,r):
    sizes=r.sum(axis=0)
    if np.any(sizes<1.e-6):
        return None
    means=(r.T@x)/sizes[:,None]
    covs=[]
    for j,mu in enumerate(means):
        diff=x-mu
        covs.append((diff.T*r[:,j])@diff/sizes[j]+np.eye(x.shape[1])*1e-6)
    return sizes/len(x),means,np.asarray(covs)

def compare_gmm(values,maximum,evaluate=True):
    """Full covariance EM. Compare BIC only on the same sample."""
    from .research import kmeans
    z,_=standardized(values)
    x=z[subsample(len(z),20000)]
    n,p=x.shape
    if n<=p+1:
        raise ValueError(_t("Too few readings to estimate covariance. Select fewer channels."))
    if np.linalg.matrix_rank(x-x.mean(0))<p:
        raise ValueError(_t("Some channels are linearly dependent. Remove redundant channels before running GMM."))
    limit=min(maximum,len(np.unique(x,axis=0)),n//(p+1))
    if limit<2:
        raise ValueError(_t("More distinct observations are needed to compare models."))
    rng=np.random.default_rng(42)
    candidates=[]
    best=None
    for k in range(1,limit+1):
        init=np.zeros(n,int) if k==1 else (yield from kmeans(x,k))-1
        top=None
        for repeat in range(1 if k==1 else 3):
            if repeat==0:
                labels=init
            else:
                # A second set of starting points for elongated shapes.
                order=np.argsort(x@rng.normal(size=p))
                labels=np.empty(n,int)
                labels[order]=np.arange(n)*k//n
            r=np.eye(k)[labels]
            last=-np.inf
            for step in range(200):
                model=maximize(x,r)
                if model is None:
                    break
                try:
                    ll,r=posterior(x,model)
                except np.linalg.LinAlgError:
                    break
                if (step%5)==0:
                    yield _t("GMM · {0}/{1} components · start {2} · iteration {3}").format(k, limit, repeat + 1, step + 1)
                if abs(ll-last)<=1e-5*n:
                    if top is None or ll>top[0]:
                        top=(ll,model)
                    break
                last=ll
        npar=int(k*(p+p*(p+1)/2)+k-1)
        if top is None:
            candidates.append([k,npar,None,None])
            continue
        ll,model=top
        bic=float(npar*np.log(n)-2*ll)
        candidates.append([k,npar,ll,bic])
        if best is None or bic<best[0]:
            best=(bic,model)
    if best is None or sum(r[3] is not None for r in candidates)<2:
        raise ValueError(_t("Too few models converged for comparison. Check the channels."))
    bic,model=best
    order=np.argsort(model[1][:,0],kind="stable")
    model=tuple(v[order] for v in model)
    k=len(order)
    probabilities=np.empty((len(z),k))
    for start in range(0,len(z),20000):
        _,probabilities[start:start+20000]=posterior(z[start:start+20000],model)
        yield _t("GMM · assigning probabilities to {0:,} of {1:,}").format(min(len(z), start + 20000), len(z))
    classes=probabilities.argmax(1)+1
    score,ns=(yield from silhouette(z,classes)) if evaluate else (None,0)
    return dict(classes=classes,probs=probabilities,models=candidates,k=k,bic=bic,nfit=n,means=model[1],
                weights=model[0],sil=score,ns=ns)

def density(values,factor):
    # Apply a separable Gaussian kernel to uniform bins beyond the observed range.
    try:
        from scipy.ndimage import gaussian_filter
    except ImportError as exc:
        raise ValueError(_t("KDE requires SciPy in QGIS Python.")) from exc
    n,p=values.shape
    if n<2 or (np.ptp(values,axis=0)==0).any():
        raise ValueError(_t("KDE needs variation on each axis. Check the channels."))
    bandwidth=values.std(0,ddof=1)*n**(-1/(p+4))*factor
    span=np.ptp(values,axis=0)
    bins=np.clip(np.ceil(5*span/bandwidth+40),256,4096 if p==1 else 512).astype(int)
    ranges=list(zip(values.min(0)-4*bandwidth,values.max(0)+4*bandwidth))
    hist,edges=np.histogramdd(values,bins=bins,range=ranges)
    steps=np.array([e[1]-e[0] for e in edges])
    if (steps<=0).any() or (steps>bandwidth).any():
        raise ValueError(_t("Bandwidth too narrow for the grid. Increase smoothing or review extreme values."))
    pdf=gaussian_filter(hist,sigma=bandwidth/steps,mode="constant")/(n*np.prod(steps))
    centers=[(e[:-1]+e[1:])/2 for e in edges]
    return centers,pdf,bandwidth,edges
