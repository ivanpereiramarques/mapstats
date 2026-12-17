"""Multivariate results and segment inspection on the Analyses tab."""
from .i18n import translate as _t
import numpy as np
from qgis.PyQt.QtCore import QSignalBlocker
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QLabel,QSpinBox,QDoubleSpinBox,QWidget,QVBoxLayout
from qgis.core import QgsWkbTypes
from qgis.gui import QgsRubberBand
from .search_panel import picker
from .widgets import row
from .contacts import contacts,PROFILE,SUMMARY,geometry
from .populations import compare_gmm,pca,density,standardized,silhouette
from .research import kmeans
from .plot import fmt

def box(lay,*items):
    widget=QWidget()
    inner=QVBoxLayout(widget)
    inner.setContentsMargins(0,0,0,0)
    row(inner,*items)
    lay.addWidget(widget)
    return widget

class Advanced:
    def init_advanced(self,lay):
        self.neighbor=picker(14)
        self.length=QSpinBox()
        self.length.setRange(0,10000000)
        self.length.setSpecialValueText(_t("Unsegmented"))
        self.length.setSingleStep(100)
        self.length.setSuffix(" m")
        self.length.setToolTip(_t("Zero keeps the overall profile. Try 1,000 m to enable the heatmap."))
        self.minobs=QSpinBox()
        self.minobs.setRange(1,1000000)
        self.minobs.setToolTip(_t("Minimum readings per heatmap cell or per side for contrast."))
        self.contact_box=box(lay,_t("Neighbor"),(self.neighbor,1),_t("Segment"),self.length,_t("Minimum N"),self.minobs)
        self.presentation=picker(22)
        self.segment=picker(15)
        self.result_box=box(lay,_t("Show"),self.presentation,(self.segment,1),None)
        self.result_box.hide()
        self.smoothing=QDoubleSpinBox()
        self.smoothing.setRange(.1,10)
        self.smoothing.setSingleStep(.1)
        self.smoothing.setValue(1.)
        self.smoothing.setToolTip(_t("Scott’s bandwidth multiplier"))
        self.smooth_label=QLabel(_t("Smoothing"))
        self.a_zone.currentIndexChanged.connect(self.update_neighbors)
        self.neighbor.currentIndexChanged.connect(self.clear_analysis)
        for ctrl in (self.length,self.minobs,self.smoothing):
            ctrl.valueChanged.connect(self.clear_analysis)
        self.presentation.currentIndexChanged.connect(self.switch_display)
        self.segment.currentIndexChanged.connect(self.switch_display)
        self.a_plot.segment_clicked.connect(self.highlight_segment)

    def update_neighbors(self,*args):
        current=self.a_zone.currentText()
        with QSignalBlocker(self.neighbor):
            self.neighbor.clear()
            self.neighbor.addItem(_t("Entire perimeter"))
            if self.ana.currentIndex()==6:
                for j,name in enumerate(getattr(self,"shapes",{})):
                    if name!=current:
                        self.neighbor.addItem(name,j)

    def calculate_contact(self,idx,zone,key,count):
        width,length,minimum=self.a_width.value(),self.length.value(),self.minobs.value()
        other=self.neighbor.currentData()
        neighbor=None if other is None else self.shapes[self.neighbor.currentText()]
        group=self.results[key]
        try:
            result=yield from contacts(group[idx],self.shapes[zone],self.src_crs,width,count,length,minimum,
                                       neighbor,None if other is None else group[other])
        except ImportError as exc:
            raise ValueError(_t("Boundary analysis requires Shapely 2 in QGIS Python.")) from exc
        info=_t("{0:,} readings · {1} bands of {2:g} m per side").format(result['nread'], count, width)
        if length:
            info+=_t(" · {0} segments").format(len(result['segments']))
        method=(_t(" | {0} | {1} bands of {2:g} m per side, negative outside and positive inside. Segment length {3} m (0 = overall), minimum {4}. Δ = inside minus outside median. Edge = nearest minus farthest band on the same side.").format(self.neighbor.currentText(), count, width, length, minimum))
        result.update(info=info,detail=method,neighbor_name=self.neighbor.currentText(),
                      headers=PROFILE,rows=result["profile"],display=0)
        return result

    def advanced_result(self,data,block,k):
        mode=data["mode"]
        values=block.values
        labels=data["labels"]
        method=" | "
        if mode==7:
            yield _t("PCA · standardizing channels and calculating components…")
            scores,variance,weights=pca(values)
            pcs=[f"PC{j+1}" for j in range(len(variance))]
            headers=[_t("Component"),_t("Variance (%)"),_t("Cumulative (%)"),*labels]
            rows=[[pc,float(v),float(c),*w.tolist()] for pc,v,c,w in zip(pcs,variance,np.cumsum(variance),weights.T)]
            info=_t("{0:,} readings · PC1 + PC2 explain {1}% of variance").format(len(block), fmt(variance[:2].sum(), 4))
            block.values=scores
            data.update(variance=variance,labels=pcs,axes=[f"{pc} ({fmt(v,4)}%)" for pc,v in zip(pcs,variance)])
            method+=_t("PCA on the correlation matrix with equal channel weights.")
        elif mode==8:
            g=yield from compare_gmm(values,k)
            block.classes,block.probs=g["classes"],g["probs"]
            data.update(gmm=g,display=0)
            headers=[_t("Components"),_t("Parameters"),_t("Log likelihood"),"BIC","Δ BIC",_t("Fit status")]
            rows=[[*r,None if r[3] is None else r[3]-g["bic"],
                   _t("Did not converge") if r[3] is None else _t("Lowest BIC") if r[0]==g["k"] else _t("Fitted")] for r in g["models"]]
            data["comparison"]=(headers,rows)
            groups=[]
            flagged=[]
            varying=np.ptp(values,axis=0)>0
            for j in range(g["k"]):
                mask=block.classes==j+1
                mean=values[mask].mean(0).tolist() if mask.any() else [None]*len(labels)
                prob=float(block.probs[mask,j].mean()) if mask.any() else None
                flat=""
                if mask.sum()>=2:
                    same=(np.ptp(values[mask],axis=0)==0)&varying
                    flat=", ".join(f"{label} = {fmt(m)}" for label,m,equal in zip(labels,mean,same) if equal)
                    if flat:
                        flagged.append(str(j+1))
                groups.append([_t("Group {0}").format(j + 1),int(mask.sum()),float(100*mask.mean()),
                               float(g["weights"][j]),prob,flat,*mean])
            data["groups"]=([_t("Group"),"N","%",_t("GMM weight"),_t("Mean P"),_t("Constant channels"),*[_t("Mean ")+a for a in labels]],groups)
            strongest=block.probs.max(axis=1)
            uncertain=strongest<.70
            data["uncertain"]=uncertain
            clouds=[]
            for j,group in enumerate(groups,1):
                mask=block.classes==j
                n=int(mask.sum())
                ambiguous=int((mask & uncertain).sum())
                clouds.append([group[0],n,ambiguous,100*ambiguous/n if n else None,
                               100*group[4] if n else None,*group[6:]])
            data["clouds"]=([_t("Group"),"N",_t("N below 70%"),_t("Uncertain (%)"),_t("Mean probability (%)"),
                             *[_t("Mean ")+label for label in labels]],clouds)
            data["display"]=2
            headers,rows=data["clouds"]
            info=(_t("One cluster was sufficient among the tested models.") if g["k"]==1 else
                  _t("{0} clusters · {1:,} of {2:,} readings below 70% (black circles).").format(g['k'], int(uncertain.sum()), len(block)))
            if g["k"]>1 and not uncertain.any():
                info=_t("{0} clusters · all {1:,} readings had at least 70% probability for the assigned group.").format(g['k'], len(block))
            if g["k"]>1 and g["k"]==len(g["models"]):
                info+=_t(" The fit reached the maximum number tested.")
            method+=_t("Lowest BIC with {0} component(s). Fitted on {1:,} of {2:,}. Silhouette {3}. ").format(g['k'], g['nfit'], len(block), fmt(g['sil'], 4))
            if flagged:
                info+=_t(" Check constant channels in groups ")+", ".join(flagged)+"."
            method+=_t("Full-covariance GMM, regularization 1e-6, seed 42. {0} (silhouette N {1}).").format(info, g['ns'])
        elif mode==9:
            yield _t("Estimating density with a Gaussian kernel…")
            centers,pdf,bandwidth,edges=density(values,self.smoothing.value())
            data.update(centers=centers,pdf=pdf,kde_edges=edges)
            headers=[*labels,_t("Density")]
            if len(labels)==1:
                rows=np.column_stack((centers[0],pdf)).tolist()
            else:
                rows=np.column_stack([a.ravel() for a in np.meshgrid(*centers,indexing="ij")]+[pdf.ravel()]).tolist()
            info=_t("{0:,} readings · bandwidth ").format(len(block)) + " × ".join(fmt(v,5) for v in bandwidth)
            method+=_t("Gaussian KDE on a grid, Scott × {0:g}. {1}").format(self.smoothing.value(), info)
        else:
            z,_=standardized(values)
            limit=min(k,len(values)-1,len(np.unique(z,axis=0)))
            rows=[]
            for j in range(2,limit+1):
                groups=yield from kmeans(values,j)
                score,n=yield from silhouette(z,groups)
                rows.append([j,score,n])
            eligible=[r for r in rows if r[1] is not None]
            if not eligible:
                raise ValueError(_t("Too few groups to evaluate the silhouette. Check the sample."))
            best=max(eligible,key=lambda r:r[1])
            headers=[_t("Groups"),_t("Mean silhouette"),_t("Evaluation N")]
            info=_t("Highest silhouette at K = {0} · {1} · {2:,} readings evaluated").format(best[0], fmt(best[1], 4), best[2])
            method+=_t("K-means from 2 to {0}, standardized Euclidean distance, seed 42. {1}").format(limit, info)
        data.update(headers=headers,rows=rows,info=info,detail=method)

    def display_options(self,data):
        mode=data["mode"]
        if mode not in (6,8):
            return
        with QSignalBlocker(self.presentation),QSignalBlocker(self.segment):
            self.presentation.clear()
            self.segment.clear()
            if mode==8:
                self.presentation.addItems([_t("BIC comparison"),_t("Selected model groups"),_t("Clusters and uncertainty")])
                self.presentation.setCurrentIndex(data["display"])
            else:
                self.presentation.addItem(_t("Cross section"))
                if data["segmented"]:
                    self.presentation.addItem(_t("Heatmap"))
                    self.segment.addItem(_t("All segments"))
                    self.segment.addItems([_t("Segment {0} · part {1}").format(r[0], r[1]) for r in data["summary"]])
                self.presentation.addItem(_t("Contrast map"))
            self.segment.setVisible(mode==6 and data.get("segmented",False))
        self.result_box.show()

    def switch_display(self,*args):
        data=self.analysis_result
        if not data or data["mode"] not in (6,8):
            return
        self.clear_highlight()
        j=self.presentation.currentIndex()
        if data["mode"]==8:
            data["headers"],data["rows"]=data[("comparison","groups","clouds")[j]]
            self.a_info.setText([_t("The lowest BIC favors {0} group(s) among the fitted models.").format(data['gmm']['k']),
                                 _t("Bars show the share of readings assigned to each group."),
                                 data["info"]][j])
        else:
            if not data["segmented"] and j:
                j=2
            self.segment.setVisible(data["segmented"] and j==0)
            index=self.segment.currentIndex() if j==0 else 0
            data["selected_segment"]=max(0,index)
            if j==0:
                data["headers"]=PROFILE
                data["rows"]=data["profiles"][index-1] if index>0 else data["profile"]
                if index>0:
                    self.highlight_segment(index-1)
                else:
                    self.a_info.setText(data["info"])
            elif j==1:
                data["headers"]=[*SUMMARY[:4],*PROFILE]
                data["rows"]=[[*r[:4],*v] for r,prof in zip(data["summary"],data["profiles"]) for v in prof]
                self.a_info.setText(_t("Click a column to highlight its segment on the map. Gray indicates too few readings."))
            else:
                data["headers"],data["rows"]=SUMMARY,data["summary"]
                self.a_info.setText(_t("Red means a higher inside median. Blue means a higher outside median. Gray indicates too few readings."))
        data["display"]=j
        self.a_plot.show_data(data)
        self.refresh_records(data)

    def highlight_segment(self,j):
        data=self.analysis_result
        if not data or data["mode"]!=6 or not 0<=j<len(data["segments"]):
            return
        self.clear_highlight()
        self.highlight=QgsRubberBand(self.iface.mapCanvas(),QgsWkbTypes.LineGeometry)
        self.highlight.setColor(QColor("#ef850a"))
        self.highlight.setWidth(5)
        self.highlight.setToGeometry(geometry(data["segments"][j]),data["metric"])
        r=data["summary"][j]
        self.a_info.setText(_t("Segment {0} · part {1} · inside N {2} · outside N {3} · Δ {4}").format(r[0], r[1], r[4], r[5], fmt(r[8])))
        if self.segment.count():
            with QSignalBlocker(self.segment):
                self.segment.setCurrentIndex(j+1)
