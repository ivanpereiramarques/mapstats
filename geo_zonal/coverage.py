"""Fraction of matching observations before patch size filtering."""
from .i18n import translate as _t
import numpy as np
from qgis.core import QgsPoint,QgsDistanceArea,QgsProject,QgsUnitTypes
from .spatial import project,mask,shape_layer

class Coverage:
    def __init__(self,opts,src,crs,ref,grid=None):
        self.crs=crs
        self.grid=grid
        shapes=opts['report']
        self.labels=[_t("Inside · ")+ref,_t("Outside · ")+ref]+[k for k in shapes if k!=ref]
        self.parts=[]
        self.rows=np.zeros((len(self.labels),4))
        self.totals=[]
        self.distance=QgsDistanceArea()
        self.distance.setSourceCrs(crs,QgsProject.instance().transformContext())
        self.distance.setEllipsoid('WGS84')
        self.planar=not crs.isGeographic() and crs.mapUnits()==QgsUnitTypes.DistanceMeters
        for i,k in enumerate([ref,None]+[k for k in shapes if k!=ref]):
            if k is None:
                self.totals.append(None)
                continue
            g=project(shapes[k],src,crs)
            self.totals.append((g.area() if self.planar else self.distance.measureArea(g))/1e6)
            self.parts.append((i,g,shape_layer(g,crs) if grid else None))

    def add(self,i,valid,matched,weights):
        a,b=int(valid.sum()),int(matched.sum())
        if np.isscalar(weights):
            km1,km2=a*weights,b*weights
        else:
            km1,km2=valid.sum(axis=1)@weights,matched.sum(axis=1)@weights
        self.rows[i]+=(a,b,km1,km2)

    def tile(self,x,y,valid,ok):
        h,w=ok.shape
        g=self.grid
        rect=g.rect(x,y,w,h)
        if self.planar:
            areas=g.dx*g.dy/1e6
        else:
            from qgis.core import QgsGeometry
            areas=np.array([self.distance.measureArea(QgsGeometry.fromRect(g.rect(x,j,1,1)))/1e6
                            for j in range(y,y+h)])
        for idx,geo,ds in self.parts:
            if not geo.boundingBox().intersects(rect):
                if idx==0:
                    self.add(1,valid,ok,areas)
                continue
            inside=mask(ds,self.crs,g,x,y,w,h)
            self.add(idx,inside&valid,inside&ok,areas)
            if idx==0:
                self.add(1,~inside&valid,~inside&ok,areas)

    def points(self,records,ok):
        from qgis.core import QgsGeometry
        for idx,geo,_ in self.parts:
            engine=QgsGeometry.createGeometryEngine(geo.constGet())
            engine.prepareGeometry()
            inside=np.zeros(len(records),bool)
            for j,(_,x,y,_) in enumerate(records):
                if j%25000==0:
                    yield _t("Checking {0} · {1:,} points").format(self.labels[idx], j)
                inside[j]=engine.intersects(QgsPoint(x,y))
            self.add(idx,inside,inside&ok,0.)
            if idx==0:
                self.add(1,~inside,~inside&ok,0.)

    def result(self,desc,view):
        headers=[_t("Extent"),_t("Valid N"),_t("Matching N"),_t("Matched (%)")]
        if self.grid:
            headers+=[_t("Polygon (km²)"),_t("Valid (km²)"),_t("Matching (km²)")]
        rows=[]
        for name,total,(a,b,km1,km2) in zip(self.labels,self.totals,self.rows):
            den,num=(km1,km2) if self.grid else (a,b)
            row=[name,int(a),int(b),float(100*num/den) if den else None]
            if self.grid:
                row.extend([total,float(km1),float(km2)])
            rows.append(row)
        unit=_t("valid area of complete cells") if self.grid else _t("points with all channels")
        scope=_t("Visible extent") if view else _t("Entire common coverage")
        return headers,rows,_t("{0} · Percentage of {1} before grouping filters. Other areas may overlap. | {2}").format(scope, unit, desc)
