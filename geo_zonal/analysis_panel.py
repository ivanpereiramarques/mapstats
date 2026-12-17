"""Analysis and reporting panel with contextual help."""
from .i18n import translate as _t, CSV_DELIMITER
import csv
import os
import tempfile
from pathlib import Path
import numpy as np
from qgis.PyQt.QtCore import Qt,QSignalBlocker
from qgis.PyQt.QtWidgets import (QDialog,QDialogButtonBox,QScrollArea,QLabel,QComboBox,
    QVBoxLayout,QListWidget,QListWidgetItem,QTabWidget,QSpinBox,QDoubleSpinBox,QFileDialog,
    QSizePolicy,QHeaderView)
from qgis.PyQt.QtGui import QColor
from qgis.core import QgsGeometry,QgsPointXY,QgsWkbTypes
from qgis.gui import QgsRubberBand
from .widgets import button,row,table,cell,CHECK,OFF,ROLE
from .export import csv_value
from .search_panel import picker
from .plot import fmt
from .analysis_plot import Plot
from .research import (paired_rows,native_rows,profiles,kmeans,make_layer,COLORS)
from .learn import QUESTIONS,correlation_hint,help_sections
from .guide import NAMES,BRIEF,METHODS,SEARCH,SEARCH_DETAILS,REVIEW

def note(txt=""):
    label=QLabel(txt)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
    return label

def populate(widget,headers,records):
    widget.setUpdatesEnabled(False)
    try:
        widget.clear()
        widget.setColumnCount(len(headers))
        widget.setHorizontalHeaderLabels(headers)
        widget.setRowCount(len(records))
        for i,record in enumerate(records):
            for j,value in enumerate(record):
                widget.setItem(i,j,cell(value))
        widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    finally:
        widget.setUpdatesEnabled(True)

def write_csv(parent,title,headers,records,method):
    path,_=QFileDialog.getSaveFileName(parent,_t("Export result"),"MapStats_"+title+".csv","CSV (*.csv)")
    if not path:
        return
    if not path.lower().endswith(".csv"):
        path+=".csv"
    fd,tmp=tempfile.mkstemp(dir=str(Path(path).parent))
    try:
        with os.fdopen(fd,"w",encoding="utf-8-sig",newline="") as stream:
            w=csv.writer(stream,delimiter=CSV_DELIMITER)
            w.writerow([csv_value(x) for x in [*headers,_t("Method and parameters")]])
            for record in records:
                w.writerow([csv_value(x) for x in [*record,method]])
        os.replace(tmp,path)
        parent.status(_t("Result saved to ")+path)
    except Exception as e:
        parent.error(e)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

from .advanced import Advanced
from .contacts import contrast_layer
from .populations import silhouette,standardized

class AnalysisPanel(Advanced):
    def analysis_page(self):
        self.highlight=None
        self.analysis_result=None
        self.analysis_keys={}
        self.custom_keys=set()
        self.analysis_context=None
        self.coverage_dialog=None
        self.guide_dialog=None
        lay=self.page(_t("4   Analyses"))
        self.ana=picker(20)
        self.ana.addItems(NAMES)
        self.a_zone=picker(14)
        self.run_analysis_btn=button(_t("Run"),self.run_analysis,primary=True)
        self.a_caption=QLabel(_t("Area"))
        self.ana_header=row(lay,self.ana,self.a_caption,(self.a_zone,1),button(_t("How to interpret"),self.explain),self.run_analysis_btn)
        self.a_x=picker(15)
        self.a_y=picker(15)
        self.a_label=QLabel(_t("Channel"))
        self.a_y_label=QLabel("Y")
        self.edit_keys=button(_t("Choose channels…"),self.pick_channels)
        self.chosen_note=note()
        self.n_label=QLabel()
        self.a_count=QSpinBox()
        self.a_count.setRange(0,200)
        self.a_count.setSpecialValueText(_t("Automatic"))
        self.width_label=QLabel(_t("Width"))
        self.a_width=QDoubleSpinBox()
        self.a_width.setRange(.01,1e6)
        self.a_width.setValue(100)
        self.a_width.setSuffix(" m")
        self.ana_options=row(lay,self.a_label,(self.a_x,1),self.a_y_label,(self.a_y,1),self.edit_keys,
            (self.chosen_note,1),self.width_label,self.a_width,self.n_label,self.a_count)
        self.other_zone=picker(14)
        for area in (self.a_zone,self.other_zone):
            area.currentTextChanged.connect(area.setToolTip)
        self.other_label=QLabel(_t("Area B"))
        self.corr_type=picker(12)
        self.corr_type.addItems(["Pearson","Spearman","Kendall"])
        self.other_zone.currentIndexChanged.connect(self.clear_analysis)
        self.corr_type.currentIndexChanged.connect(self.clear_analysis)
        self.corr_type.currentTextChanged.connect(self.method_hint)
        self.ana_options.addWidget(self.other_label)
        self.ana_options.addWidget(self.other_zone,1)
        self.ana_options.addWidget(self.corr_type)
        self.a_brief=note()
        lay.addWidget(self.a_brief)
        self.a_tabs=QTabWidget()
        self.a_scroll=QScrollArea()
        self.a_plot=Plot()
        self.a_scroll.setWidget(self.a_plot)
        self.a_scroll.setWidgetResizable(True)
        self.a_tabs.addTab(self.a_scroll,_t("Plot"))
        self.a_table=table([])
        self.a_table.cellDoubleClicked.connect(self.inspect_area)
        self.a_tabs.addTab(self.a_table,_t("Table"))
        self.a_tabs.setMinimumHeight(155)
        lay.addWidget(self.a_tabs,1)
        self.a_info=note()
        self.a_reset=button(_t("Clear selection"),self.drop_selection)
        self.a_map=button(_t("Create layer"),self.analysis_layer)
        self.a_csv=button("CSV",self.analysis_csv)
        self.a_fig=button("PNG / SVG",self.analysis_figure)
        row(lay,(self.a_info,1),self.a_reset,self.a_map,self.a_csv,self.a_fig)
        self.ana.currentIndexChanged.connect(self.setup_analysis)
        self.a_plot.selected.connect(self.select_range)
        for ctrl in (self.a_x,self.a_y,self.a_zone):
            ctrl.currentIndexChanged.connect(self.clear_analysis)
        self.a_count.valueChanged.connect(self.clear_analysis)
        self.a_width.valueChanged.connect(self.clear_analysis)
        self.init_advanced(lay)
        # Put method-specific controls above the plot.
        for position,widget in [(2,self.contact_box),(3,self.result_box)]:
            lay.removeWidget(widget)
            lay.insertWidget(position,widget)
        lay.itemAt(1).layout().addWidget(self.smooth_label)
        lay.itemAt(1).layout().addWidget(self.smoothing)
        self.setup_analysis()

    def compare_layout(self,paired):
        # Give the two area selectors equal space in one row.
        top,bottom=self.ana_header,self.ana_options
        if paired==(bottom.indexOf(self.a_zone)>=0):
            return
        for widget in (self.a_caption,self.a_zone,self.edit_keys,self.chosen_note):
            if top.indexOf(widget)>=0:
                top.removeWidget(widget)
            else:
                bottom.removeWidget(widget)
        if paired:
            top.insertWidget(1,self.edit_keys)
            top.insertWidget(2,self.chosen_note,1)
            bottom.insertWidget(0,self.a_caption)
            bottom.insertWidget(1,self.a_zone,1)
        else:
            top.insertWidget(1,self.a_caption)
            top.insertWidget(2,self.a_zone,1)
            pos=bottom.indexOf(self.width_label)
            bottom.insertWidget(pos,self.edit_keys)
            bottom.insertWidget(pos+1,self.chosen_note,1)

    def method_hint(self,*_):
        i=self.ana.currentIndex()
        self.a_brief.setText(correlation_hint(self.corr_type.currentText()) if i==13 else BRIEF[i])

    def explain(self,search=False):
        i=self.ana.currentIndex()
        question,answer=QUESTIONS[i]
        if self.guide_dialog:
            self.guide_dialog.close()
            self.guide_dialog.deleteLater()
        dialog=QDialog(self)
        dialog.setWindowTitle("MapStats · "+(_t("Similar areas") if search else NAMES[i]))
        dialog.resize(625,405 if i==13 else 345)
        lay=QVBoxLayout(dialog)
        help_sections(lay,_t("Which criterion should I use?") if search else question,
                      SEARCH if search else answer,
                      SEARCH_DETAILS if search else METHODS[i]+"\n\n"+REVIEW)
        row(lay,None,button(_t("Close"),dialog.close))
        self.guide_dialog=dialog
        dialog.show()

    def show_coverage(self,result):
        headers,records,desc=result
        if self.coverage_dialog:
            self.coverage_dialog.close()
            self.coverage_dialog.deleteLater()
        dialog=QDialog(self)
        dialog.setWindowTitle(_t("MapStats · reference match"))
        dialog.resize(880,380)
        lay=QVBoxLayout(dialog)
        lay.addWidget(note(desc))
        grid=table(headers)
        populate(grid,headers,records)
        lay.addWidget(grid,1)
        lay.addWidget(note(_t("The calculation includes the reference even when Exclude reference is selected. A blank cell means no valid coverage.")))
        method=self.description+" | "+records[0][0]+" | "+desc
        row(lay,button(_t("How to interpret"),lambda:self.explain(True)),None,
            button(_t("Export CSV"),lambda:write_csv(self,_t("Match"),headers,records,method),primary=True),
            button(_t("Close"),dialog.close))
        self.coverage_dialog=dialog
        self.coverage_report=result
        self.status(_t("Match · inside ")+fmt(records[0][3],5)+_t("% · outside ")+fmt(records[1][3],5)+"%")
        dialog.show()

    def load_analysis(self):
        self.analysis_keys={}
        self.custom_keys.clear()
        if self.coverage_dialog:
            self.coverage_dialog.close()
        self.setup_analysis()

    def setup_analysis(self,*args):
        i=self.ana.currentIndex()
        multi=i in (2,3,4,5,7,8,10,11,12,13,14,15)
        self.contact_box.setVisible(i==6)
        self.smoothing.setVisible(i==9)
        self.smooth_label.setVisible(i==9)
        self.a_map.setText({6:_t("Create lines"),7:_t("Create PCA points"),8:_t("Create groups")}.get(i,_t("Create layer")))
        self.compare_layout(i==12)
        self.method_hint()
        for ctrl in (self.edit_keys,self.chosen_note):
            ctrl.setVisible(multi)
        for ctrl in (self.a_x,self.a_label):
            ctrl.setVisible(not multi)
        self.a_label.setText("X" if i in (1,9) else _t("Channel"))
        self.a_y.setVisible(i in (1,9))
        self.a_y_label.setVisible(i in (1,9))
        for ctrl in (self.a_caption,self.a_zone):
            ctrl.setVisible(i not in (3,4,15))
        self.a_caption.setText(_t("Reference") if i in (2,11) else _t("Area A") if i==12 else _t("Area"))
        self.other_zone.setVisible(i==12)
        self.other_label.setVisible(i==12)
        self.corr_type.setVisible(i==13)
        for ctrl in (self.a_count,self.n_label):
            ctrl.setVisible(i in (0,5,6,8,10,14))
        for ctrl in (self.width_label,self.a_width):
            ctrl.setVisible(i==6)
        self.a_map.setVisible(i in (0,1,5,6,7,8,9))
        self.a_reset.setVisible(i in (0,1,7,9))
        with QSignalBlocker(self.a_count):
            self.a_count.setSpecialValueText(_t("Automatic") if i==0 else "")
            lo,hi,value,title={0:(0,200,0,_t("Bins")),5:(2,12,3,_t("Groups")),6:(1,100,5,_t("Bands per side")),8:(2,12,5,_t("Max. components")),10:(2,12,6,_t("Max. groups")),14:(2,12,2,_t("Groups"))}.get(i,(0,1,0,""))
            self.n_label.setText(title)
            self.a_count.setRange(lo,hi)
            self.a_count.setValue(value)
        if self.current and self.results:
            active=self.current.channel
            compatible=[key for key,group in self.results.items() if
                        group[0].channel.raster==active.raster and
                        (active.raster or group[0].channel.layer.id()==active.layer.id())]
            self.analysis_context=(id(self.current),self.style_spec.label(self.current))
            for target in ("compare","cluster"):
                if target not in self.custom_keys:
                    self.analysis_keys[target]=compatible.copy()
            with QSignalBlocker(self.a_zone),QSignalBlocker(self.a_x),QSignalBlocker(self.a_y):
                self.a_zone.clear()
                if i==1:
                    self.a_zone.addItem(_t("All areas"),-1)
                for j,label in enumerate(self.shapes):
                    self.a_zone.addItem(label,j)
                self.a_zone.setCurrentIndex(0 if i==1 else self.area.currentIndex())
                for combo in (self.a_x,self.a_y):
                    combo.clear()
                    for key,group in self.results.items():
                        combo.addItem(self.style_spec.label(group[0]),key)
                self.a_x.setCurrentIndex(self.a_x.findData(active.name))
                other=next((k for k in compatible if k!=active.name),active.name)
                if i==9:
                    self.a_y.insertItem(0,_t("Univariate"))
                    self.a_y.setCurrentIndex(0)
                else:
                    self.a_y.setCurrentIndex(self.a_y.findData(other))
            with QSignalBlocker(self.other_zone):
                self.other_zone.clear()
                if i==12:
                    for j,name in enumerate(self.shapes):
                        self.other_zone.addItem(name,j)
                    self.other_zone.setCurrentIndex(1 if self.a_zone.currentIndex()==0 and len(self.shapes)>1 else 0)
            for area in (self.a_zone,self.other_zone):
                area.setToolTip(area.currentText())
            self.update_neighbors()
            self.keys_note()
        self.clear_analysis()

    def group_key(self):
        return "cluster" if self.ana.currentIndex() in (5,7,8,10,13,14,15) else "compare"

    def keys_note(self):
        txt="  ·  ".join(self.style_spec.items[k]["label"] for k in self.analysis_keys.get(self.group_key(),[]))
        self.chosen_note.setText(txt if len(txt)<=64 else txt[:61]+"…")
        self.chosen_note.setToolTip(txt)

    def pick_channels(self):
        target=self.group_key()
        dlg=QDialog(self)
        dlg.setWindowTitle(_t("MapStats · analysis channels"))
        dlg.resize(490,385)
        lay=QVBoxLayout(dlg)
        lay.addWidget(note(_t("Use rasters or fields from one point layer.") if target=="cluster" else
            _t("Choose channels to compare. Avoid selecting the same variable twice.")))
        lst=QListWidget()
        for key,group in self.results.items():
            item=QListWidgetItem(group[0].channel.label)
            item.setData(ROLE,key)
            item.setCheckState(CHECK if key in self.analysis_keys[target] else OFF)
            lst.addItem(item)
        lay.addWidget(lst)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        row(lay,button(_t("Clear"),lambda:[lst.item(j).setCheckState(OFF) for j in range(lst.count())]),None,buttons)
        if dlg.exec():
            keys=[lst.item(j).data(ROLE) for j in range(lst.count()) if lst.item(j).checkState()==CHECK]
            if not keys:
                self.status(_t("Previous selection retained. Select one or more channels."))
                return
            self.analysis_keys[target]=keys
            self.custom_keys.add(target)
            self.keys_note()
            self.clear_analysis()

    def inspect_area(self,row,column):
        data=self.analysis_result
        if not data or data["mode"]!=15 or self.job is not None:
            return
        name=data["rows"][row][0]
        keys=self.analysis_keys["cluster"].copy()
        self.custom_keys.add("cluster")
        self.ana.setCurrentIndex(8)
        self.a_zone.setCurrentText(name)
        self.analysis_keys["cluster"]=keys
        self.keys_note()
        self.a_count.setValue(2)
        self.status(_t("Check the channels and click Run to compare one and two clusters in ")+name+".")

    def clear_highlight(self):
        if self.highlight is not None:
            self.iface.mapCanvas().scene().removeItem(self.highlight)
            self.highlight=None

    def clear_analysis(self,*args):
        self.clear_highlight()
        self.analysis_result=None
        self.result_box.hide()
        self.a_plot.clear()
        self.a_tabs.setTabText(1,_t("Table"))
        self.a_table.setRowCount(0)
        self.a_table.setColumnCount(0)
        self.a_info.setText(_t("Click Run to calculate."))
        for btn in (self.a_map,self.a_reset,self.a_fig,self.a_csv):
            btn.setEnabled(False)

    def run_analysis(self):
        self.clear_analysis()
        self.start(self.compute_analysis(),self.analysis_ready)

    def compute_analysis(self):
        try:
            import matplotlib
        except ImportError as e:
            raise ValueError(_t("Analyses requires Matplotlib in the QGIS Python environment.")) from e
        i=self.ana.currentIndex()
        idx=self.a_zone.currentData()
        zone=self.a_zone.currentText()
        k=self.a_count.value()
        keys=[self.a_x.currentData()]
        if i==1 or (i==9 and self.a_y.currentData() is not None):
            keys.append(self.a_y.currentData())
            if keys[0]==keys[1]:
                raise ValueError(_t("Choose different channels for the X and Y axes."))
        if i in (2,3,4,5,7,8,10,11,12,13,14,15):
            keys=self.analysis_keys[self.group_key()]
        labels=[self.style_spec.items[key]['label'] for key in keys]
        if i>=6:
            # Omit a repeated layer name when all axes share the same source.
            layers={self.results[key][0].channel.layer.name() for key in keys}
            if len(layers)==1:
                prefix=next(iter(layers))+" · "
                short=[name[len(prefix):] if name.startswith(prefix) else name for name in labels]
                if all(short) and len(set(short))==len(short):
                    labels=short
        title=NAMES[i]+(" · "+zone if i not in (3,4,15) else "")
        data=dict(mode=i,title=title,labels=labels,ref=zone)
        method=title+" | "+" / ".join(keys)
        yield _t("Preparing ")+title+"…"
        if i>=11:
            from .diagnostics import diagnostic
            try:
                return (yield from diagnostic(self,data,keys,idx,k))
            except ImportError as exc:
                raise ValueError(_t("This calculation requires SciPy in QGIS Python.")) from exc
        if i in (0,1,5,7,8,9,10):
            series=[]
            for j,name in enumerate(self.shapes):
                if idx not in (-1,j):
                    continue
                samples=[self.results[key][j] for key in keys]
                block=yield from paired_rows(samples,self.shapes[name],self.src_crs,i in (0,1,9))
                if len(block):
                    block.color=self.style_spec.color(samples[0]) if i==0 else self.style_spec.legend.get(name,COLORS[j%len(COLORS)])
                    series.append(block)
            if not series:
                raise ValueError(_t("No complete readings for this selection. Check channels, coverage and reviews."))
            if i==1 and len(series)>1 and len({r.color for r in series})==1:
                for j,r in enumerate(series):
                    r.color=COLORS[j%len(COLORS)]
            data.update(series=series)
            if len(keys)>1:
                method+=" | "+(_t("Coarsest common grid, nearest neighbor") if series[0].raster else _t("Matched by feature and position"))
        if i==0:
            v=series[0].values[:,0]
            if not k:
                q1,q3=np.percentile(v,[25,75])
                step=2*(q3-q1)/len(v)**(1/3)
                k=1 if v[-1]==v[0] else int(np.clip(np.ceil((v[-1]-v[0])/step if step else np.sqrt(len(v))),1,80))
            counts,edges=np.histogram(v,bins=k)
            data.update(edges=edges,counts=counts,median=float(np.median(v)))
            headers=[_t("From"),_t("To"),"N","%"]
            records=[[float(a),float(b),int(n),100*int(n)/len(v)] for a,b,n in zip(edges,edges[1:],counts)]
            info=_t("{0:,} readings · {1} bins · median {2}").format(len(v), k, fmt(data['median']))
            method+=_t(" | {0} bins, upper bound excluded except in the last bin").format(k)
        elif i==1:
            headers=[_t("Area"),_t("Pairs"),_t("Pearson r"),_t("Mean X"),_t("Mean Y")]
            records=[]
            limit=max(50,60000//len(series))
            for d in series:
                x,y=d.values.T
                corr=float(np.corrcoef(x,y)[0,1]) if np.ptp(x)>0 and np.ptp(y)>0 else None
                records.append([d.zone,len(d),corr,float(x.mean()),float(y.mean())])
            n=sum(len(d) for d in series)
            drawn=sum(min(len(d),limit) for d in series)
            info=_t("{0:,} pairs · {1} {2}").format(n, len(series), _t('area') if len(series) == 1 else _t('areas'))
            if drawn<n:
                info+=_t(" · {0:,} shown, selection uses all points").format(drawn)
        elif i in (2,3,4):
            if len(self.shapes)>500:
                raise ValueError(_t("Select up to 500 areas at a time or group by unit."))
            try:
                p=profiles(self.results,keys,zone if i==2 else None)
            except ImportError as e:
                raise ValueError(_t("Unit comparison requires SciPy in QGIS Python.")) from e
            data.update(p)
            if i==2:
                headers=[_t("Area"),_t("Index (0–100)"),_t("Distance"),_t("Minimum N")]
                records=p["ranking"]
            elif i==3:
                headers=[_t("Area"),*p["names"]]
                records=[[label,*v.tolist()] for label,v in zip(p["names"],p["sim"])]
            else:
                headers=[_t("Node"),_t("Branch A"),_t("Branch B"),_t("Distance"),_t("Area count")]
                names=p["names"].copy()
                records=[]
                for j,(a,b,distance,n) in enumerate(p["tree"],1):
                    names.append(_t("Merge {0}").format(j))
                    records.append([names[-1],names[int(a)],names[int(b)],float(distance),int(n)])
            info=_t("{0} areas · {1} channels used · {2} areas with incomplete data").format(len(p['names']), len(p['channels']), p['omitted'])
            if i==3 and len(p['names'])>60:
                info+=_t(" · Some labels omitted. See the table for all names.")
            method=title+" | "+" / ".join(p["channels"])+_t(" | P10, Q1, P50, Q3 and P90 standardized by channel. RMS distance, index 100/(1+d), average linkage.")
        elif i==5:
            block=series[0]
            block.classes=yield from kmeans(block.values,k)
            headers=[_t("Group"),"N","%",*[_t("Mean ")+label for label in labels]]
            records=[]
            for j in range(1,k+1):
                a=block.values[block.classes==j]
                records.append([_t("Group {0}").format(j),len(a),100*len(a)/len(block),*a.mean(axis=0).tolist()])
            score,ns=yield from silhouette(standardized(block.values)[0],block.classes)
            info=_t("{0:,} readings in {1} groups · silhouette {2} (N {3})").format(len(block), k, fmt(score, 4), ns)
            method+=" | "+info
            method+=_t(" | K-means, K={0}, scaled by SD, 5 starts, seed 42, up to 50,000 rows for fitting").format(k)
        elif i==6:
            data.update((yield from self.calculate_contact(idx,zone,keys[0],k)))
        else:
            yield from self.advanced_result(data,series[0],k)
        if i>=6:
            headers,records,info=data["headers"],data["rows"],data["info"]
            method+=data["detail"]
        data.update(headers=headers,rows=records,method=self.description+" | "+method,info=info)
        return data

    def refresh_records(self,data):
        limit=3000
        populate(self.a_table,data["headers"],data["rows"][:limit])
        total=len(data["rows"])
        self.a_tabs.setTabText(1,_t("Table") if total<=limit else _t("Table · {0} of {1} (full CSV)").format(limit, total))

    def analysis_ready(self,data):
        self.a_tabs.setCurrentIndex(0)
        self.a_plot.show_data(data)
        self.refresh_records(data)
        self.display_options(data)
        self.analysis_result=data
        self.a_info.setText(data["info"])
        self.a_info.setToolTip(data["method"])
        self.a_fig.setEnabled(True)
        self.a_csv.setEnabled(True)
        if data["mode"]==6:
            self.a_map.setEnabled(True)
        if data["mode"] in (5,7,8):
            data["selection"]=[np.ones(len(data["series"][0]),bool)]
            self.a_map.setEnabled(True)
        self.status(data["method"])

    def drop_selection(self):
        self.clear_highlight()
        self.a_plot.selection=None
        self.a_plot.update()
        self.a_map.setEnabled(False)
        self.a_reset.setEnabled(False)
        if self.analysis_result and self.analysis_result["mode"]==7:
            self.analysis_result["selection"]=[np.ones(len(self.analysis_result["series"][0]),bool)]
            self.a_map.setEnabled(True)
            self.a_info.setText(self.analysis_result["info"])
        elif self.analysis_result:
            self.analysis_result.pop("selection",None)
            self.a_info.setText(self.analysis_result['info'])
            self.status(self.analysis_result["method"])

    def select_range(self,box):
        try:
            left,right,low,high,closed=box
            data=self.analysis_result
            sels=[]
            for series in data["series"]:
                x=series.values[:,0]
                inside=(x>=left)&((x<=right) if closed else (x<right))
                if data["mode"] in (1,7) or (data["mode"]==9 and len(data["labels"])==2):
                    y=series.values[:,1]
                    inside&=(y>=low)&(y<=high)
                sels.append(inside)
            data["selection"]=sels
            self.clear_highlight()
            total=sum(int(s.sum()) for s in sels)
            self.a_map.setEnabled(total>0)
            self.a_reset.setEnabled(True)
            bounds=_t("X from {0} to {1}").format(fmt(left), fmt(right))
            if data["mode"] in (1,7) or (data["mode"]==9 and len(data["labels"])==2):
                bounds+=_t(" · Y from {0} to {1}").format(fmt(low), fmt(high))
            self.a_info.setText(_t("Selection · {0:,} readings").format(total))
            self.status(bounds)
            if not total:
                return
            from .raster_search import transform
            canvas=self.iface.mapCanvas()
            dst=canvas.mapSettings().destinationCrs()
            points=[]
            every=max(1,int(np.ceil(total/5000)))
            offset=0
            for series,sel in zip(data["series"],sels):
                xy=series.xy[sel]
                tr=transform(series.crs,dst)
                for x,y in xy[(-offset)%every::every]:
                    points.append(tr.transform(float(x),float(y)))
                offset+=len(xy)
            self.highlight=QgsRubberBand(canvas,QgsWkbTypes.PointGeometry)
            self.highlight.setColor(QColor("#e44919"))
            self.highlight.setWidth(2)
            self.highlight.setIconSize(7)
            self.highlight.setToGeometry(QgsGeometry.fromMultiPointXY(points),dst)
            if total>len(points):
                self.status(bounds+_t(" · {0:,} symbols previewed. Create layer keeps the full selection.").format(len(points)))
        except Exception as e:
            self.error(e)

    def analysis_layer(self):
        data=self.analysis_result
        if not data or ("selection" not in data and data["mode"]!=6):
            return
        def ready(layer):
            layer.setCustomProperty("GeoZonal/metodo",data["method"])
            self.project.addMapLayer(layer)
            self.clear_highlight()
            n=layer.featureCount()
            if data["mode"]==6:
                self.status(_t("Temporary layer · {0:,} boundary segment(s). Export the layer to keep it.").format(n))
                return
            self.status(_t("Temporary layer · {0:,} {1}. Export the layer to keep it.").format(n, _t('point') if n == 1 else _t('points')))
        if data["mode"]==6:
            self.start(contrast_layer(data),ready)
            return
        name={5:_t("Groups"),7:_t("Components"),8:_t("GMM groups")}.get(data["mode"],_t("Selection"))
        self.start(make_layer(data["series"],data["selection"],data["labels"],
                              name+" · "+data["title"]),ready)

    def analysis_csv(self):
        data=self.analysis_result
        suffix=""
        if data["mode"] in (6,8):
            suffix=" | "+self.presentation.currentText()
            if data.get("selected_segment"):
                suffix+=_t(" | Segment {0}").format(data['selected_segment'])
        write_csv(self,NAMES[data['mode']].replace("/","-"),data['headers'],data['rows'],data['method']+suffix)

    def analysis_figure(self):
        path,form=QFileDialog.getSaveFileName(self,_t("Save figure"),"MapStats_"+self.ana.currentText(),
                                             "PNG (*.png);;SVG (*.svg)")
        if not path:
            return
        if not path.lower().endswith((".png",".svg")):
            path+=".svg" if "svg" in form.lower() else ".png"
        try:
            self.a_plot.save(path)
            self.status(_t("Figure saved to ")+path)
        except Exception as e:
            self.error(e)
