"""Render Matplotlib figures with Agg without loading another Qt backend."""
from .i18n import translate as _t
import numpy as np
from qgis.PyQt.QtCore import Qt,QPoint,QRect,QTimer,pyqtSignal
from qgis.PyQt.QtGui import QImage,QPainter,QColor,QPen
from qgis.PyQt.QtWidgets import QWidget,QToolTip
from .plot import fmt
from .research import COLORS

def label_step(n):
    # Show the full matrix on screen and in the table. Limit the labels
    # to avoid allocating gigabytes for hundreds of units.
    return max(1,(n+59)//60)

def figure(data):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    mode=data["mode"]
    n=len(data.get("names",[]))
    if mode==3:
        n=min(n,60)
    height=max(3.2,.32*n+1) if mode in (2,3,4) else 3.5
    width=max(8.4,.48*n+3) if mode==3 else 8.4
    if mode in (12,14,15):
        height=max(3.5,1.3+.34*min(len(data["rows"]),40))
    if mode==13:
        height=max(4,.38*min(n,50)+2)
        width=max(8.4,.6*min(n,50)+4)
    if mode==11:
        width=max(8.4,min(28,len(data["labels"])*1.4+3))
        height=4.3
    fig=Figure(figsize=(width,height),dpi=105,layout="constrained")
    FigureCanvasAgg(fig)
    ax=fig.subplots()
    ax.set_facecolor("#ffffff")
    ax.tick_params(colors="#34505e",labelsize=8,length=2)
    for side,edge in ax.spines.items():
        edge.set_visible(side in ("left","bottom"))
        edge.set_color("#bfd1d7")
    ax.set_axisbelow(True)
    if mode not in (3,4):
        ax.grid(axis="x" if mode in (2,5) else "y",color="#e3ebee",linewidth=.7)
    def axes(x,y):
        ax.set_xlabel(x,fontsize=9,color="#254252")
        ax.set_ylabel(y,fontsize=9,color="#254252")
    if mode==0:
        edges=data["edges"]
        ax.bar(edges[:-1],data["counts"],width=np.diff(edges),align="edge",
               facecolor=data["series"][0].color,alpha=.85,edgecolor="white",linewidth=.8)
        ax.axvline(data["median"],color="#21394a",linestyle="--",linewidth=1.4,label=_t("Median ")+fmt(data["median"]))
        ax.legend(frameon=False,fontsize=8)
        axes(data["labels"][0],_t("Reading count"))
    elif mode==1:
        rng=np.random.default_rng(23)
        limit=max(50,60000//len(data["series"]))
        for d in data["series"]:
            vals=d.values if len(d)<=limit else d.values[rng.choice(len(d),limit,replace=False)]
            ax.scatter(vals[:,0],vals[:,1],c=d.color,label=d.zone,s=15 if len(vals)<2000 else 5,alpha=.68,linewidths=0)
        if len(data["series"])<=10:
            ax.legend(frameon=False,fontsize=8,loc="best",ncol=2)
        axes(*data["labels"])
    elif mode==2:
        order=data["ranking"]
        pos=np.arange(len(order))
        ax.barh(pos,[r[1] for r in order],height=.58,color=["#c97734" if r[0]==data["ref"] else "#177970" for r in order])
        ax.set_yticks(pos,[r[0] for r in order])
        for i,(_,value,_,_) in enumerate(order):
            ax.text(value+1,i,fmt(value,4),va="center",fontsize=8,color="#27404c")
        ax.set_xlim(0,112)
        ax.invert_yaxis()
        axes(_t("Similarity to ")+data["ref"]+_t(" (0 to 100)"),"")
    elif mode==3:
        from matplotlib.colors import LinearSegmentedColormap
        cmap=LinearSegmentedColormap.from_list("sea",["#f6f7ee","#b7dfd2","#4aab9c","#084e51"])
        image=ax.imshow(data["sim"],cmap=cmap,vmin=0,vmax=100,aspect="auto")
        fig.colorbar(image,ax=ax,pad=.02,label=_t("Similarity index"))
        count=len(data["names"])
        stride=label_step(count)
        ax.set_xticks(range(0,count,stride),data["names"][::stride],rotation=32,ha="right")
        ax.set_yticks(range(0,count,stride),data["names"][::stride])
        if n<=25:
            for (i,j),value in np.ndenumerate(data["sim"]):
                ax.text(j,i,fmt(value,3),ha="center",va="center",color="white" if value>=67 else "#13394b",fontsize=8)
    elif mode==4:
        from scipy.cluster.hierarchy import dendrogram
        dendrogram(data["tree"],labels=data["names"],orientation="right",ax=ax,
                   leaf_font_size=8,above_threshold_color="#166768",color_threshold=0)
        axes(_t("Distance between profiles · average linkage"),"")
    elif mode==5 or (mode==8 and data.get("display")==1):
        labels=[r[0] for r in data["rows"]]
        vals=[r[2] for r in data["rows"]]
        ax.barh(range(len(vals)),vals,color=COLORS[:len(vals)],height=.58)
        ax.set_yticks(range(len(vals)),labels)
        for i,val in enumerate(vals):
            ax.text(val+1,i,fmt(val,4)+" %",va="center",fontsize=8)
        ax.invert_yaxis()
        ax.set_xlim(0,max(vals)*1.12+6)
        axes(_t("Share of readings (%)"),"")
    elif mode==6 and not data.get("display"):
        a=np.array([r[1:] for r in data["rows"]],dtype=float)
        x=(a[:,0]+a[:,1])/2
        ax.axvline(0,color="#b7672c",ls="--",lw=1.4,label=_t("Threshold"))
        ax.fill_between(x,a[:,4],a[:,6],color="#74c2b3",alpha=.38,label=_t("Q1 to Q3"))
        ax.plot(x,a[:,5],"o-",ms=4,lw=1.8,color="#0e6d66",label=_t("Median"))
        ax.legend(fontsize=8,ncol=3,frameon=False)
        axes(_t("Distance to boundary (m)    ·    Outside (−)    /    Inside (+)"),data["labels"][0])
    else:
        if mode>=11:
            from .diagnostic_plot import draw as advanced_figure
        else:
            from .advanced_plot import advanced_figure
        advanced_figure(fig,ax,data,axes)
    title=data["title"]
    if mode==6:
        if data.get("neighbor_name")!=_t("Entire perimeter"):
            title+=" × "+data["neighbor_name"]
        if data.get("selected_segment"):
            title+=_t(" · Segment {0}").format(data['selected_segment'])
    ax.set_title(title,loc="left",fontsize=11,color="#183e51",fontweight="bold",pad=9)
    return fig,ax

class Plot(QWidget):
    selected=pyqtSignal(object)
    segment_clicked=pyqtSignal(int)

    def univariate(self):
        return self.data["mode"]==0 or (self.data["mode"]==9 and len(self.data["labels"])==1)

    def heat(self):
        return self.data["mode"]==6 and self.data.get("display")==1
    def __init__(self):
        super().__init__()
        self.setMouseTracking(True)
        self.fig=self.ax=self.image=self.drag=self.selection=None
        self.timer=QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.redraw)
        self.setMinimumSize(380,160)

    def clear(self):
        self.timer.stop()
        if self.fig is not None:
            self.fig.clear()
        self.fig=self.ax=self.image=self.drag=self.selection=None
        self.data=None
        self.setMinimumSize(380,160)
        self.update()

    def show_data(self,data):
        self.clear()
        self.data=data
        self.fig,self.ax=figure(data)
        self.setCursor(Qt.CursorShape.CrossCursor if data["mode"] in (0,1,7,9) or self.heat() else Qt.CursorShape.ArrowCursor)
        n=len(data.get("names",[]))
        if data["mode"]==3:
            n=min(n,60)
        self.setMinimumSize(max(470,195+45*n) if data['mode']==3 else 470,
                            max(216,110+28*n) if data["mode"] in (2,3,4) else 216)
        if data["mode"] in (12,14,15):
            self.setMinimumSize(530,max(220,104+26*min(40,len(data["rows"]))))
        elif data["mode"]==13:
            self.setMinimumSize(max(550,270+56*min(n,50)),max(290,140+32*min(n,50)))
        elif data["mode"]==11:
            self.setMinimumSize(max(560,220+115*min(20,len(data["labels"]))),285)
        elif data["mode"]==8 and data["display"]==2:
            self.setMinimumHeight(max(230,100+18*data["gmm"]["k"]))
        self.redraw()

    def resizeEvent(self,event):
        if self.fig is not None:
            self.timer.start(90)

    def redraw(self):
        if self.fig is None:
            return
        w,h=self.width(),self.height()
        fig=self.fig
        fig.set_size_inches(w/fig.dpi,h/fig.dpi)
        fig.canvas.draw()
        a=np.asarray(fig.canvas.buffer_rgba())
        self.image=QImage(a.tobytes(),a.shape[1],a.shape[0],a.shape[1]*4,QImage.Format.Format_RGBA8888).copy()
        self.update()

    def save(self,path):
        fig,_=figure(self.data)
        try:
            dpi=min(220,int(np.sqrt(22000000/np.prod(fig.get_size_inches()))))
            fig.savefig(path,dpi=dpi,bbox_inches="tight",facecolor="white")
        finally:
            fig.clear()

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            p.fillRect(self.rect(),QColor("white"))
            if self.image is not None:
                p.drawImage(0,0,self.image)
            if self.ax is not None and (self.drag or self.selection):
                x1,x2,y1,y2=self.drag or self.selection
                if self.univariate():
                    y1,y2=self.ax.get_ylim()
                a,b=self.ax.transData.transform([(x1,y1),(x2,y2)])
                rect=QRect(QPoint(round(a[0]),self.image.height()-round(a[1])),
                           QPoint(round(b[0]),self.image.height()-round(b[1]))).normalized()
                p.setPen(QPen(QColor("#b7580c"),1))
                p.setBrush(QColor(247,144,37,50))
                p.drawRect(rect)
        finally:
            p.end()

    def coords(self,event,clip=False):
        if self.ax is None or self.image is None or (self.data["mode"] not in (0,1,7,9) and not self.heat()):
            return None
        x,y=event.pos().x(),self.image.height()-event.pos().y()
        box=self.ax.bbox
        if not clip and not box.contains(x,y):
            return None
        return self.ax.transData.inverted().transform((np.clip(x,box.x0,box.x1),np.clip(y,box.y0,box.y1)))

    def mousePressEvent(self,event):
        pt=self.coords(event)
        if pt is not None and event.button()==Qt.MouseButton.LeftButton:
            x,y=pt
            if self.heat():
                index=int(np.clip(self.data["dist"].searchsorted(x,side="right")-1,0,len(self.data["segments"])-1))
                self.segment_clicked.emit(index)
                return
            self.drag=(x,x,y,y)
            self.start=event.pos()

    def mouseMoveEvent(self,event):
        pt=self.coords(event,bool(self.drag))
        if pt is None:
            return
        x,y=pt
        if self.drag:
            self.drag=(self.drag[0],x,self.drag[2],y)
            self.update()
        else:
            if self.data["mode"]==0:
                e=self.data["edges"]
                if x<e[0] or x>e[-1]:
                    QToolTip.hideText()
                    return
                j=np.clip(e.searchsorted(x,side="right")-1,0,len(e)-2)
                msg=_t("{0} to {1} · n = {2}").format(fmt(e[j]), fmt(e[j + 1]), self.data['counts'][j])
            elif self.heat():
                j=int(np.clip(self.data["dist"].searchsorted(x,side="right")-1,0,len(self.data["segments"])-1))
                count=self.data["count"]
                k=int(np.clip(np.floor(y/self.data["width"])+count,0,2*count-1))
                r=self.data["profiles"][j][k]
                msg=_t("Segment {0} · {1} · N {2} · median {3}").format(j + 1, r[0], r[3], fmt(r[6]))
            else:
                msg=f"X {fmt(x)}   Y {fmt(y)}"
            QToolTip.showText(self.mapToGlobal(event.pos()),msg,self)

    def mouseReleaseEvent(self,event):
        if not self.drag:
            return
        x,y=self.coords(event,True)
        left,right=sorted((self.drag[0],x))
        low,high=sorted((self.drag[2],y))
        self.drag=None
        exact=True
        if (event.pos()-self.start).manhattanLength()<=4:
            if self.data["mode"]==0:
                e=self.data["edges"]
                if x<e[0] or x>e[-1]:
                    self.update()
                    return
                j=int(np.clip(e.searchsorted(x,side="right")-1,0,len(e)-2))
                left,right=e[j:j+2]
                exact=j==len(e)-2
            else:
                dx,dy=(np.diff(self.ax.get_xlim())[0]*6/self.ax.bbox.width,np.diff(self.ax.get_ylim())[0]*6/self.ax.bbox.height)
                left,right,low,high=x-dx,x+dx,y-dy,y+dy
        self.selection=(left,right,low,high)
        self.update()
        self.selected.emit((*self.selection,exact))
