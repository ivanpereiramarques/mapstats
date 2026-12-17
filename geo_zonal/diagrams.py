"""Interactive plots with independent axes for each channel in the area layout."""
from .i18n import translate as _t, THOUSANDS
import math
import numpy as np
from qgis.PyQt.QtCore import Qt,QPointF,QRectF,pyqtSignal
from qgis.PyQt.QtGui import QPen,QColor,QFont,QFontMetrics,QPainter
from qgis.PyQt.QtWidgets import QWidget,QToolTip
from .plot import BoxPlot,fmt

class Diagrams(BoxPlot):
    clicked=pyqtSignal(object,int,bool)
    TOP,STEP=53,48

    def __init__(self,by_area=False):
        super().__init__()
        self.by_area=by_area
        self.last_hit=None
        self.last_index=-1
        self.style_spec=None
        self.hits=[]

    def load(self,groups,style=None):
        self.groups=list(groups)
        self.style_spec=style or self.style_spec
        self.last_hit=None
        self.hits=[]
        self.selected=(-1,-1)
        if self.groups and self.style_spec:
            opt=self.style_spec.opt
            self.vertical=opt["vertical" if self.by_area else "compare_vertical"]
            n=len(groups)
            if self.by_area:
                self.cols=min(n,opt["columns"])
                self.step=305 if self.vertical else 170
                self.setMinimumSize(max(470,self.cols*255),self.TOP+math.ceil(n/self.cols)*self.step+6)
            elif self.vertical:
                self.setMinimumSize(max(550,102+n*143),216)
            else:
                self.setMinimumSize(535,self.TOP+n*self.STEP+44)
        self.update()

    def mark(self,s,i):
        self.selected=(next((j for j,obj in enumerate(self.groups) if s is obj),-1),i)
        self.update()

    def draw(self,p,w,h,interactive,single=None):
        solo=single is not None
        groups=[single] if solo else self.groups
        by_area=solo or self.by_area
        if not solo:
            p.fillRect(QRectF(0,0,w,h),QColor("#ffffff"))
        if not groups:
            return
        style=self.style_spec
        opt=style.opt
        v=self.vertical
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if interactive:
            self.hits=[]
        def line(x,y,xx,yy,col="#d8e5e8",size=1):
            p.setPen(QPen(QColor(col),size))
            p.drawLine(QPointF(float(x),float(y)),QPointF(float(xx),float(yy)))
        def text(x,y,width,value,align=Qt.AlignmentFlag.AlignLeft,bold=False,size=12,col="#244353"):
            font=QFont("Segoe UI")
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(col))
            value=QFontMetrics(font).elidedText(str(value),Qt.TextElideMode.ElideRight,max(1,int(width)))
            p.drawText(QRectF(x,y-11,width,22),align|Qt.AlignmentFlag.AlignVCenter,value)
        def limits(series):
            desc=[s.graph for s in series if s.graph['N']]
            a,b=("Minimum","Maximum") if opt["outliers"] else ("Lower whisker","Upper whisker")
            lo=min((d[a] for d in desc),default=0.)
            hi=max((d[b] for d in desc),default=1.)
            if opt["mean"] and desc:
                lo=min(lo,min(d["Mean"] for d in desc))
                hi=max(hi,max(d["Mean"] for d in desc))
            pad=(hi-lo)*.08 if hi>lo else max(.5,abs(lo)*.05)
            return lo-pad,hi+pad
        ctr,rt=Qt.AlignmentFlag.AlignHCenter,Qt.AlignmentFlag.AlignRight
        name=groups[0].zone if by_area else style.label(groups[0])
        detail="Q1 – Q3"
        if opt["median"]: detail+=_t("     │  Median")
        if opt["mean"]: detail+=_t("     ×  Mean")
        if opt["outliers"]: detail+=_t("     ○  Outliers")
        if solo:
            text(8,19,w-16,style.label(single),ctr,True,17)
            count=f"{single.graph['N']:,}".replace(","," ")
            text(8,41,w-16,f"{name}  ·  n = {count}",ctr)
        else:
            text(14,22,w-334,name,bold=True,size=16)
            text(w-320,22,303,detail,rt)
            line(12,43,w-12,43)
        n=len(groups)
        if not by_area:
            lo,hi=limits(groups)
        for j,s in enumerate(groups):
            d=s.graph
            selected=interactive and self.selected[0]==j
            if solo:
                lo,hi=limits(groups)
                r=QRectF(6,54,w-12,h-60)
            elif by_area:
                lo,hi=limits([s])
                column=w/self.cols
                r=QRectF(j%self.cols*column+5,self.TOP+j//self.cols*self.step,column-10,self.step-8)
            elif v:
                column=(w-88)/n
                r=QRectF(73+j*column,self.TOP,column,h-self.TOP-5)
            else:
                r=QRectF(5,self.TOP+j*self.STEP,w-10,self.STEP)
            x,y,rw,rh=r.x(),r.y(),r.width(),r.height()
            if selected:
                p.fillRect(r,QColor("#edf7f8"))
            if by_area and not solo:
                line(x+4,y+1,x+rw-4,y+1,style.color(s),3)
                text(x+5,y+20,rw-10,style.label(s),ctr,True,14)
                text(x+6,y+rh-16,rw-12,f"n = {d['N']:,}".replace(",",THOUSANDS),ctr)
            if v:
                start=y+rh-(12 if solo else 38 if by_area else 58)
                end=y+(42 if by_area and not solo else 14)
                low=x+76 if by_area else 72
                high=x+rw-12 if by_area else w-16
                mid=(low+high)/2 if by_area else x+rw/2
                if not by_area:
                    text(x+3,y+rh-32,rw-6,s.zone,ctr,True,13)
                    text(x+3,y+rh-13,rw-6,f"n = {d['N']}",ctr)
            else:
                start=x+35 if solo else x+17 if by_area else min(275,w*.227)
                end=x+rw-35 if solo else x+rw-17 if by_area else w-92
                low=y+7 if solo else y+37 if by_area else self.TOP
                high=y+rh-32 if solo else y+rh-64 if by_area else self.TOP+n*self.STEP
                mid=(low+high)/2 if by_area else y+rh*.48
                if not by_area:
                    text(14,mid,start-23,s.zone,bold=True,size=13)
                    text(end+5,mid,74,f"n {d['N']}",rt)
            if by_area or j==0:
                steps=max(2,min(9,int(abs(start-end)/(44 if v else 84))))
                rough=(hi-lo)/steps
                order=10**math.floor(math.log10(max(rough,1e-300)))
                step=next(k*order for k in (1,2,2.5,5,10,20) if k*order>=rough)
                for tick in np.arange(np.ceil(lo/step),np.floor(hi/step)+1)*step:
                    a=start+(end-start)*(tick-lo)/(hi-lo)
                    if v:
                        line(low,a,high,a)
                        text(low-74,a,67,fmt(tick or 0,7),rt)
                    else:
                        line(a,low,a,high)
                        text(max(0,min(w-82,a-41)),high+17,82,fmt(tick or 0,7),ctr)
                if v: line(low,start,low,end,"#98afb6")
                else: line(start,high,end,high,"#98afb6")
            if interactive:
                self.hits.append((r,start,end,mid,lo,hi))
            if not d["N"]:
                text(mid-62 if v else (start+end)/2-65,(start+end)/2 if v else mid,130,_t("No readings"),ctr)
                continue
            def at(t,z=0):
                a=start+(end-start)*(t-lo)/(hi-lo)
                return QPointF(mid+z,a) if v else QPointF(a,mid+z)
            thick=opt["weight"]
            edge=style.edge(s)
            fill=QColor(style.color(s))
            fill.setAlphaF(opt["opacity"]/100)
            half=(41 if v else 21) if solo else min(32,rw*.16) if v else (16 if by_area else 11)
            a,b=d["Lower whisker"],d["Upper whisker"]
            p.setPen(QPen(QColor(edge),thick))
            p.drawLine(at(a),at(d["Q1"]))
            p.drawLine(at(d["Q3"]),at(b))
            for t in (a,b):
                p.drawLine(at(t,-half*.55),at(t,half*.55))
            p.setBrush(fill)
            p.drawRect(QRectF(at(d["Q1"],-half),at(d["Q3"],half)).normalized())
            if opt["median"] or d["Q1"]==d["Q3"]:
                p.setPen(QPen(QColor(edge),thick+1.3))
                p.drawLine(at(d["Median"],-half),at(d["Median"],half))
            if opt["mean"]:
                t=at(d["Mean"])
                p.setPen(QPen(QColor("#354450"),1.8))
                for k in (-1,1):
                    p.drawLine(t+QPointF(-5,k*5),t+QPointF(5,-k*5))
            if opt["outliers"] and d["Outliers"]:
                p.setBrush(QColor("#ffffff"))
                p.setPen(QPen(QColor(style.color(s)),1.45))
                values=s.graph_v
                for arr in (values[:values.searchsorted(a)],values[values.searchsorted(b,side="right"):]):
                    if len(arr)>2*abs(end-start):
                        arr=lo+np.unique(np.round((arr-lo)/(hi-lo)*abs(end-start)))*(hi-lo)/abs(end-start)
                    for value in arr:
                        p.drawEllipse(at(float(value)),3.45,3.45)
            if selected:
                i=self.selected[1]
                if i>=0 and s.state[i]==0 and lo<=s.v[i]<=hi:
                    p.setPen(QPen(QColor("#ffffff"),1.4))
                    p.setBrush(QColor("#ee6515"))
                    p.drawEllipse(at(s.v[i]),5,5)

    def hit(self,point,cycle=False):
        for j,(rect,start,end,mid,lo,hi) in enumerate(self.hits):
            if not rect.contains(QPointF(point)) or j>=len(self.groups):
                continue
            s=self.groups[j]
            u,w=(point.y(),point.x()) if self.vertical else (point.x(),point.y())
            if abs(w-mid)>(40 if self.vertical else 21) or not min(start,end)<=u<=max(start,end):
                return s,-1,False
            value=lo+(u-start)/(end-start)*(hi-lo)
            arr=s.graph_v
            if len(arr)==0:
                return s,-1,False
            i=s.nearest(value)
            d=s.graph
            if not self.style_spec.opt["outliers"] and not d["Lower whisker"]<=s.v[i]<=d["Upper whisker"]:
                return s,-1,False
            if self.style_spec.opt["outliers"] and abs(w-mid)<=10:
                tol=(hi-lo)*6/abs(end-start)
                left=int(arr.searchsorted(value-tol))
                right=int(arr.searchsorted(value+tol,side='right'))
                # Cycle through outlier symbols only.
                cut=int(arr.searchsorted(d["Lower whisker"]))
                top=int(arr.searchsorted(d["Upper whisker"],side='right'))
                low_n=max(0,min(right,cut)-left)
                high_n=max(0,right-max(left,top))
                total=low_n+high_n
                if total:
                    key=(j,left,right,len(arr),s.hidden,s.excluded)
                    if self.last_hit==key:
                        idx=(self.last_index+int(cycle))%total
                    else:
                        ii=min(int(arr.searchsorted(value)),len(arr)-1)
                        options=[(left,min(right,cut),0),(max(left,top),right,low_n)]
                        idx=min((abs(float(arr[k])-value),base+k-aa)
                                for aa,bb,base in options if bb>aa
                                for k in (max(aa,min(bb-1,ii)),max(aa,min(bb-1,ii-1))))[1]
                    if cycle:
                        self.last_hit=key
                        self.last_index=idx
                    ii=left+idx if idx<low_n else max(left,top)+idx-low_n
                    return s,ii if s.shown is None else int(s.shown[ii]),total
            return s,i,False
        return None,-1,False

    def mousePressEvent(self,event):
        right=event.button()==Qt.MouseButton.RightButton
        s,i,count=self.hit(event.pos(),not right)
        if s is not None:
            self.clicked.emit(s,i,right)

    def mouseMoveEvent(self,event):
        s,i,count=self.hit(event.pos())
        if s is None:
            QToolTip.hideText()
            return
        txt=_t("{0} · {1}\nMedian {2} · Q1 {3} · Q3 {4}").format(s.zone, self.style_spec.label(s), fmt(s.graph['Median']), fmt(s.graph['Q1']), fmt(s.graph['Q3']))
        if i>=0:
            loc,x,y=s.location(i)
            txt+=f"\n{fmt(s.v[i],11)}  ·  {loc}\nX {fmt(x,12)}   Y {fmt(y,12)}   {s.channel.crs.authid()}"
            if count>1:
                txt+=_t("\n{0} nearby outliers. Click again to cycle through them.").format(count)
        QToolTip.showText(self.mapToGlobal(event.pos()),txt,self)

    def resizeEvent(self,event):
        self.hits=[]
        self.update()
