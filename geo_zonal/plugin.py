"""Exploratory analysis dock for QGIS 3.44 and 4."""
from .i18n import translate as _t, DECIMAL
import os
import re
import time
import traceback
from datetime import datetime
from qgis.PyQt.QtCore import Qt, QTimer, QSignalBlocker, QEvent, QSize
from qgis.PyQt.QtGui import QIcon, QColor
from qgis.PyQt.QtWidgets import (QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QCheckBox, QTreeWidget,
    QTreeWidgetItem, QLineEdit, QLabel, QTabWidget, QScrollArea, QTableView, QSpinBox,
    QFileDialog, QMessageBox, QSizePolicy, QStyledItemDelegate, QToolBar, QFrame)
from qgis.core import (Qgis, QgsProject, QgsRasterLayer, QgsVectorLayer,
    QgsCoordinateTransform, QgsPointXY, QgsMessageLog)
from qgis.gui import QgsVertexMarker
from .spatial import analyze, number, TYPES
from .stats import Channel, COLUMNS, COLUMN_LABELS, STATES, bounds
from .search_panel import SearchPanel
from .sketch import SketchPanel,QUICK
from .analysis_panel import AnalysisPanel
from .plot import fmt
from .diagrams import Diagrams
from .style import Appearance,StyleDialog,legend_colors
from qgis.PyQt.QtWidgets import QMenu
from qgis.PyQt.QtGui import QCursor
from .export import save
from .widgets import (button,row,setup_table,table,cell,Readings,ROLE,CHECK,OFF,STRETCH,FIT)

from .variables import Variables,VIRTUAL
from .sessions import Sessions,inputs as capture_inputs
from .formulas import bind,provenance

def combo():
    c=QComboBox()
    c.setMinimumContentsLength(12)
    c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    return c


class UnitEditor(QStyledItemDelegate):
    def createEditor(self,parent,option,index):
        if index.column()==2:
            return super().createEditor(parent,option,index)
        return None


class PanelPage(QScrollArea):
    """Preserve tabs and the footer when space is limited."""
    def __init__(self,content):
        super().__init__()
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setWidget(content)

    def sizeHint(self):
        return self.widget().sizeHint().boundedTo(QSize(1000,310))


class Panel(QDockWidget,SearchPanel,SketchPanel,AnalysisPanel,Variables,Sessions):
    def __init__(self,iface):
        super().__init__("MapStats",iface.mainWindow())
        self.setObjectName("GeoZonalDock")  # Preserve existing dock positions.
        # Keep spin boxes in the same locale as the displayed values.
        from qgis.PyQt.QtCore import QLocale
        from .i18n import LANGUAGE
        self.setLocale(QLocale("en_US" if LANGUAGE=="en" else "pt_BR"))
        self.iface=iface
        self.project=QgsProject.instance()
        self.results={}
        self.current=None
        self.obs=-1
        self.history=[]
        self.job=None
        self.marker=None
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.step)
        self.tip=QLabel()
        self.tip.setMinimumWidth(100)
        self.tip.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        self.cancel_button=button(_t("Cancel"),self.cancel)
        self.cancel_button.hide()
        self.tabs=QTabWidget()
        base=QWidget()
        self.setWidget(base)
        layout=QVBoxLayout(base)
        layout.setContentsMargins(6,3,6,4)
        layout.setSpacing(3)
        layout.addWidget(self.tabs)
        self.project_button=button(_t("Project…"),self.project_menu,_t("Save or restore a project entry, or export a local report"))
        row(layout,(self.tip,1),self.cancel_button,self.project_button,button(_t("Help"),self.help))
        self.init_sketch()
        self.inputs()
        self.output()
        self.similar()
        self.analysis_page()
        self.tabs.setTabEnabled(3,False)
        self.tabs.setTabEnabled(1,False)
        self.tabs.setTabEnabled(2,False)
        self.refresh()
        # QGIS may finish restoring dock areas after show().
        self.position_timer=QTimer(self)
        self.position_timer.setSingleShot(True)
        self.position_timer.timeout.connect(self.check_position)
        self.visibilityChanged.connect(self.visibility)
        self.project.cleared.connect(self.reset_project)

    def event(self,event):
        # Child widgets handle their own events.
        if event.type()==QEvent.Type.MouseButtonDblClick and not self.isFloating():
            event.accept()
            return True
        return super().event(event)

    def center_on_qgis(self):
        main=self.iface.mainWindow()
        area=main.screen().availableGeometry().adjusted(14,32,-14,-14)
        self.setFloating(True)
        self.resize(min(1010,area.width()),min(500,area.height()))
        desired=main.geometry().center()-self.rect().center()
        x=max(area.left(),min(desired.x(),area.right()-self.width()+1))
        y=max(area.top(),min(desired.y(),area.bottom()-self.height()+1))
        self.move(x,y)
        self.show()
        self.raise_()
        self.activateWindow()

    def _valid_dock(self,main):
        if main.dockWidgetArea(self)==Qt.DockWidgetArea.NoDockWidgetArea:
            return False
        bounds=self.geometry()
        if not main.rect().contains(bounds) or bounds.isEmpty():
            return False
        # A dock without a reserved area may cover the menus at (0, 0).
        blocked=[main.menuWidget(),main.centralWidget()]
        blocked.extend(main.findChildren(QToolBar,options=Qt.FindChildOption.FindDirectChildrenOnly))
        return not any(w is not None and w.isVisible() and not w.isWindow()
                       and bounds.intersects(w.geometry()) for w in blocked)

    def check_position(self,initial=False):
        main=self.iface.mainWindow()
        if self.isHidden() or not main.isVisible() or main.isMinimized():
            return
        from qgis.PyQt.QtWidgets import QApplication
        if self.isFloating():
            # Respect the chosen position, including monitors to the left.
            if initial:
                return
            frame=self.frameGeometry()
            top=frame.adjusted(0,0,0,24-frame.height())
            for screen in QApplication.screens():
                hit=screen.availableGeometry().intersected(top)
                if hit.width()>=100 and hit.height()>=12:
                    return
            self.center_on_qgis()
            return
        if self._valid_dock(main):
            return
        # Qt deliberately positions inactive tabs off screen.
        if main.tabifiedDockWidgets(self) and not self.geometry().intersects(main.rect()):
            return
        area=main.dockWidgetArea(self)
        if area==Qt.DockWidgetArea.NoDockWidgetArea:
            # Retry through QMainWindow to avoid duplicate registration with QGIS.
            main.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea,self)
        layout=main.layout()
        layout.invalidate()
        layout.activate()
        if initial or self.isFloating() or self._valid_dock(main):
            return
        # The dock was registered but still overlaps the main interface.
        main.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea,self)
        layout.activate()
        if not self._valid_dock(main):
            self.center_on_qgis()

    def page(self,name):
        page=QWidget()
        self.tabs.addTab(PanelPage(page),name)
        layout=QVBoxLayout(page)
        layout.setContentsMargins(8,7,8,7)
        layout.setSpacing(6)
        return layout

    def inputs(self):
        lay=self.page(_t("1   Data"))
        self.poly=combo()
        self.mode=combo()
        self.mode.addItems([_t("By polygon"),_t("By map unit")])
        self.mode.setMinimumContentsLength(20)
        self.field=combo()
        self.selected=QCheckBox(_t("Selected only"))
        self.poly.currentIndexChanged.connect(self.fields)
        self.mode.currentIndexChanged.connect(self.fields)
        row(lay,_t("Polygons"),(self.poly,2),self.mode,_t("Field"),(self.field,1),self.selected)
        self.tree=QTreeWidget()
        self.tree.setItemDelegate(UnitEditor(self.tree))
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels([_t("Layer and variable"),_t("Source"),_t("Unit (double-click)")])
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0,STRETCH)
        self.tree.header().setSectionResizeMode(1,FIT)
        self.tree.setColumnWidth(2,175)
        self.tree.setAlternatingRowColors(True)
        self.tree.setMinimumHeight(60)
        self.tree.itemChanged.connect(self.item_changed)
        self.filter=QLineEdit()
        self.filter.setPlaceholderText(_t("Filter bands and fields…"))
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(self.filter_items)
        row(lay,(self.filter,1),self.quick_button(),
            button(_t("Calculator…"),self.calculator,_t("Create, edit or remove an index or ratio.")), 
            button(_t("Clear"),lambda:self.mark()),button(_t("Refresh layers"),self.refresh))
        lay.addWidget(self.tree,1)
        self.counter=QLabel()
        self.erase=button(_t("Clear sketch"),self.clear_sketch)
        self.erase.setEnabled(False)
        row(lay,(self.counter,1),button(_t("Draw area"),self.begin_sketch,
            _t("Click to add vertices to a temporary polygon. Right-click to finish.")),self.erase,
            button(_t("Calculate statistics"),self.calculate,primary=True))

    def output(self):
        lay=self.page(_t("2   Statistics and boxplots"))
        self.var=combo()
        self.area=combo()
        self.var.currentIndexChanged.connect(self.change_variable)
        self.area.currentIndexChanged.connect(self.change_area)
        self.export_type=combo()
        for name,kind in ((_t("Excel · editable boxplots"),"xlsx"),(_t("CSV · summary"),"summary"),
                (_t("CSV · readings"),"raw"),(_t("Current plot · PNG"),"png"),(_t("Current plot · SVG"),"svg"),
                (_t("Excel · tables only"),"tables"),(_t("Single boxplot · PNG"),"single_png"),
                (_t("Single boxplot · SVG"),"single_svg"),(_t("Single boxplot · Excel"),"single_xlsx")):
            self.export_type.addItem(name,kind)
        self.export_type.setMinimumContentsLength(21)
        self.export_type.setToolTip(_t("A single boxplot uses the current variable and area. PNG and SVG follow the plot orientation. Excel creates editable vertical boxes."))
        row(lay,_t("Variable"),(self.var,3),_t("Area"),(self.area,2),self.export_type,button(_t("Export"),self.export,primary=True))
        self.views=QTabWidget()
        self.scroll=QScrollArea()
        self.chart=Diagrams()
        self.chart.clicked.connect(self.graph_pick)
        self.scroll.setWidget(self.chart)
        self.scroll.setWidgetResizable(True)
        self.views.addTab(self.scroll,"Boxplots")
        self.summary=table([_t("Area")]+COLUMN_LABELS+[_t("NoData / nulls"),_t("Hidden"),_t("Excluded")])
        self.summary.cellClicked.connect(lambda i,j:self.area.setCurrentIndex(i))
        self.views.addTab(self.summary,_t("Table by area"))
        self.raw=setup_table(QTableView())
        self.model=Readings()
        self.raw.setModel(self.model)
        self.raw.horizontalHeader().setSectionResizeMode(STRETCH)
        self.raw.selectionModel().currentRowChanged.connect(self.read_row)
        self.views.addTab(self.raw,_t("Area readings"))
        self.matrix=Diagrams(True)
        self.matrix.clicked.connect(self.graph_pick)
        self.matrix_scroll=QScrollArea()
        self.matrix_scroll.setWidget(self.matrix)
        self.matrix_scroll.setWidgetResizable(True)
        self.views.addTab(self.matrix_scroll,_t("Compare channels"))
        corner=QWidget()
        controls=QHBoxLayout(corner)
        controls.setContentsMargins(0,0,0,0)
        self.vertical=QCheckBox("Vertical")
        self.vertical.setToolTip(_t("Change orientation here and in PNG or SVG exports."))
        self.vertical.toggled.connect(self.set_orientation)
        controls.addWidget(self.vertical)
        controls.addWidget(button(_t("Colors and layout…"),self.appearance))
        self.views.setCornerWidget(corner)
        self.views.currentChanged.connect(self.view_changed)
        self.views.setMinimumHeight(140)
        lay.addWidget(self.views,1)
        self.detail=QLabel()
        self.detail.setTextFormat(Qt.TextFormat.PlainText)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.detail.setMinimumWidth(100)
        self.detail.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        self.low=button(_t("Minimum"),lambda:self.extreme(False),_t("Go to minimum"))
        self.next_lower=button(_t("↓ Lower"),lambda:self.step_value(False),_t("Find the next lower value, skipping ties and excluded readings"))
        self.next_higher=button(_t("↑ Higher"),lambda:self.step_value(True),_t("Find the next higher value, skipping ties and excluded readings"))
        self.high=button(_t("Maximum"),lambda:self.extreme(True),_t("Go to maximum"))
        self.go=button(_t("Locate"),self.locate,_t("Center the map on the selected reading"))
        row(lay,self.low,self.next_lower,self.next_higher,self.high,(self.detail,1),self.go)
        self.hide_btn=button(_t("Hide from plot"),lambda:self.review(1),
            _t("Redraw the plot and its scale. The table and search still use the reading."))
        self.drop_btn=button(_t("Exclude from analysis"),lambda:self.review(2),
            _t("Remove the reading from the table, boxplot and automatic reference for this variable and area."))
        self.restore=button(_t("Restore reading"),lambda:self.review(0))
        self.undo=button(_t("Undo"),self.undo_review)
        self.clear=button(_t("Clear marker"),self.unmark)
        row(lay,self.hide_btn,self.drop_btn,self.restore,self.undo,None,self.clear)

    def page_changed(self,k):
        if k!=0:
            self.sketch.stop()
        if k==3 and self.current:
            if self.analysis_context!=(id(self.current),self.style_spec.label(self.current)):
                self.setup_analysis()
            self.status(_t("Choose an analysis and click Run. Drag to select points in histograms and scatter plots."))
        elif self.highlight is not None:
            self.clear_highlight()
        if k==2:
            self.status(_t("Choose a source and a criterion. Save any temporary layers you want to keep."))
        elif k==1 and self.current:
            self.status(self.description)
        elif k==0:
            self.status(_t("Check the selected channels. Refresh the list if the layers change."))

    def view_changed(self,k):
        self.vertical.setVisible(k in (0,3))
        if self.current:
            with QSignalBlocker(self.vertical):
                self.vertical.setChecked((self.matrix if k==3 else self.chart).vertical)
        if k==2 and self.obs>=0:
            self.raw.scrollTo(self.model.index(self.obs,0))
        if k==0 and self.current:
            self.show_area()

    def show_area(self):
        k=self.area.currentIndex()
        if self.chart.vertical:
            x=73+(k+.5)*(self.chart.width()-88)/max(1,len(self.groups))
            self.scroll.ensureVisible(int(x),0,64,0)
        else:
            self.scroll.ensureVisible(0,int(self.chart.TOP+(k+.5)*self.chart.STEP),0,20)

    def set_orientation(self,vertical):
        if not self.current:
            return
        matrix=self.views.currentIndex()==3
        self.style_spec.opt["vertical" if matrix else "compare_vertical"]=vertical
        plot=self.matrix if matrix else self.chart
        plot.load(plot.groups,self.style_spec)
        plot.mark(self.current,self.obs)
        if not matrix:
            self.show_area()

    def status(self,text):
        self.tip.setTextFormat(Qt.TextFormat.PlainText)
        self.tip.setText(text)
        self.tip.setToolTip(text)

    def help(self):
        QMessageBox.information(self,_t("MapStats · quick guide"),
            _t("""1. Select a polygon layer. Use Quick select to choose channels and Calculator to define values for each point or pixel. By map unit merges polygons with the same field value. By polygon uses the field as an optional label.

2. Click a boxplot to locate a reading. Click again to cycle through nearby outliers. Right-click to review readings. Locate shows the point or cell center. Whiskers use 1.5 × IQR. Hiding a reading redraws the plot. Excluding it also updates the statistics. Reviews apply to the current area and variable until the next calculation.

3. Select a reading or an extreme. Lower and Higher skip ties and exclusions. Hidden readings are still available.

4. Select Vertical to rotate the plot. Single boxplot exports the current area and variable as a transparent PNG or SVG, or an editable vertical chart in Excel.

5. Raster and point searches include the reference area. Select Exclude reference to search only outside it. Save temporary results to keep them.

6. For a quick check, select channels on the Data tab and click Draw area. Left-click to add vertices and right-click to finish. Esc cancels the temporary sketch.

7. In Analyses, choose a method and click Run. Open How to interpret for guidance. In Similar areas, Match (%) is the share of valid observations that meet the criteria.

8. Use Project to save named settings or analyses, then save the QGIS project. Restore recalculates using current layers. HTML reports use saved snapshots or the current tab.

For permanent polygons, you can also use the separate Geo Magic Wand plugin."""))

    def visibility(self,shown):
        if shown:
            self.position_timer.start(180)
        else:
            self.position_timer.stop()
        if shown and not self.job:
            self.refresh()
        if not shown:
            self.sketch.stop()
            self.clear_highlight()
            self.unmark()
        if self.outline is not None:
            self.outline.setVisible(shown and self.poly.currentData()==QUICK)

    def reset_project(self):
        self.definitions.clear()
        self.cancel()
        self.clear_sketch()
        self.clear_analysis()
        self.tabs.setTabEnabled(3,False)
        self.unmark()
        self.results={}
        self.shapes={}
        self.groups=[]
        self.current=None
        self.history.clear()
        self.chart.load([])
        self.matrix.load([])
        self.model.load(None)
        self.rule_rows=[]
        self.tabs.setCurrentIndex(0)
        self.tabs.setTabEnabled(1,False)
        self.tabs.setTabEnabled(2,False)
        self.refresh()

    def refresh(self):
        last=self.poly.currentData()
        old={it.data(0,ROLE):(it.checkState(0),it.text(2)) for it in getattr(self,"leaves",[])}
        self.leaves=[]
        with QSignalBlocker(self.poly),QSignalBlocker(self.tree):
            self.poly.clear()
            self.tree.clear()
            layers=self.project.layerTreeRoot().layerOrder()
            active=self.iface.activeLayer()
            for layer in layers:
                if layer is None or not layer.isValid():
                    continue
                if isinstance(layer,QgsVectorLayer) and layer.geometryType()==Qgis.GeometryType.Polygon:
                    self.poly.addItem(layer.name(),layer.id())
                    continue
                raster=isinstance(layer,QgsRasterLayer)
                if raster:
                    provider=layer.dataProvider()
                    items=[(b,layer.bandName(b) or _t("Band {0}").format(b)) for b in range(1,layer.bandCount()+1)
                           if number(provider.dataType(b)) in TYPES]
                elif isinstance(layer,QgsVectorLayer) and layer.geometryType()==Qgis.GeometryType.Point:
                    items=[(f.name(),f.name()) for f in layer.fields() if f.isNumeric()]
                else:
                    continue
                if not items:
                    continue
                parent=QTreeWidgetItem(self.tree,[layer.name(),"Raster" if raster else _t("Points"),""])
                parent.setFlags(parent.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
                parent.setCheckState(0,OFF)
                for key,name in items:
                    ref=(layer.id(),key,raster)
                    state,unit=old.get(ref,(OFF,""))
                    leaf=QTreeWidgetItem(parent,[name,_t("Band ")+str(key) if raster else _t("Field"),unit])
                    leaf.setData(0,ROLE,ref)
                    leaf.setFlags(leaf.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsUserCheckable)
                    leaf.setCheckState(0,state)
                    leaf.setToolTip(2,_t("Examples include ppm, %, nT and mGal. The label does not convert values."))
                    self.leaves.append(leaf)
                parent.setExpanded(len(items)<=12)
            self.add_virtual_items(old)
            if self.draft is not None:
                self.poly.addItem(self.draft.name(),QUICK)
            idx=self.poly.findData(last or (active.id() if active else ""))
            if idx>=0:
                self.poly.setCurrentIndex(idx)
        self.fields()
        self.filter_items()
        self.item_changed()
        if not self.results:
            self.status(_t("Select a polygon layer and channels. Null and NoData values are skipped."))

    def fields(self,*args):
        layer=self.zone_layer()
        temporary=self.poly.currentData()==QUICK
        self.erase.setEnabled(self.draft is not None)
        if self.outline is not None:
            self.outline.setVisible(temporary)
        for ctrl in (self.mode,self.field,self.selected):
            ctrl.setEnabled(not temporary)
        last=self.field.currentData()
        self.field.clear()
        if not self.mode.currentIndex():
            self.field.addItem(_t("FID only"),"")
        if layer:
            for f in layer.fields():
                self.field.addItem(f.name(),f.name())
        k=self.field.findData(last or "")
        if k<0 and self.mode.currentIndex():
            k=next((i for i in range(self.field.count()) if re.search(r"unidade|sigla|litolog|unit|litholog",self.field.itemText(i),re.I)),0)
        if k>=0:
            self.field.setCurrentIndex(k)

    def item_changed(self,*_):
        n=sum(it.checkState(0)==CHECK for it in self.leaves)
        self.counter.setText(_t("{0} of {1} variables selected").format(n, len(self.leaves)))

    def filter_items(self,*_):
        term=self.filter.text().casefold().strip()
        for it in self.leaves:
            it.setHidden(term not in (it.parent().text(0)+" "+it.text(0)).casefold())
        for k in range(self.tree.topLevelItemCount()):
            p=self.tree.topLevelItem(k)
            p.setHidden(all(p.child(i).isHidden() for i in range(p.childCount())))
            if term and not p.isHidden():
                p.setExpanded(True)

    def mark(self):
        with QSignalBlocker(self.tree):
            for it in self.leaves:
                it.setCheckState(0,OFF)
        self.item_changed()

    def calculate(self,after=None,confirmed=False):
        self.sketch.stop()
        layer=self.zone_layer()
        if not layer:
            self.status(_t("Use Draw area or add a polygon layer and refresh the list."))
            return
        if self.history and not confirmed and QMessageBox.question(self,_t("New analysis"),_t("Replace the results and discard this session’s reviews?"))!=QMessageBox.StandardButton.Yes:
            return
        channels=[]
        names=set()
        for it in self.leaves:
            if it.checkState(0)!=CHECK:
                continue
            lid,key,raster=it.data(0,ROLE)
            if lid==VIRTUAL:
                try:
                    ch=bind(self.definitions[key],self.project)
                except Exception as e:
                    self.error(e)
                    return
                ch.unit=it.text(2).strip()
                while ch.name in names:
                    ch.name+=_t(" (calculated)")
                names.add(ch.name)
                channels.append(ch)
                continue
            src=self.project.mapLayer(lid)
            if not src:
                self.status(_t("A layer was removed from the project. Refresh the list."))
                return
            label=f"{src.name()} · {it.text(0)}"
            if raster and src.bandCount()==1 and it.text(0).lower().startswith(("band 1","banda 1")):
                label=src.name()
            name=label
            i=2
            while name in names:
                name=f"{label} ({i})"
                i+=1
            names.add(name)
            channels.append(Channel(src,key,name,raster,src.crs(),it.text(2).strip()))
        field=self.field.currentData()
        grouped=bool(self.mode.currentIndex())
        sel=self.selected.isChecked()
        if layer is self.draft:
            field,grouped,sel="",False,False
        desc="{0} · {1} · {2} · {3} · {4:%d/%m/%Y %H:%M}".format(layer.name(), self.mode.currentText(), field or 'FID', _t('selection') if sel else _t('entire layer'), datetime.now())
        if layer is self.draft:
            desc=_t("Temporary area · {0:%d/%m/%Y %H:%M}").format(datetime.now())
        crs=layer.crs()
        snapshot=capture_inputs(self)
        def completed(value):
            self.last_inputs=snapshot
            formulas="".join(" | "+provenance(ch) for ch in channels if ch.calc)
            self.loaded(value,desc+formulas,crs)
            if after is not None:
                after()
        self.start(analyze(layer,sel,field,grouped,channels),completed)


    def start(self,job,done):
        if self.job is not None:
            return
        self.job=job
        self.done=done
        self.tabs.setEnabled(False)
        self.project_button.setEnabled(False)
        self.cancel_button.show()
        self.status(_t("Starting…"))
        self.timer.start(8)

    def finish(self):
        self.timer.stop()
        self.job=None
        self.done=None
        self.tabs.setEnabled(True)
        self.project_button.setEnabled(True)
        self.cancel_button.hide()

    def cancel(self):
        if self.job is not None:
            self.job.close()
            self.finish()
            self.status(_t("Canceled. No new results were added."))

    def error(self,e):
        QgsMessageLog.logMessage(traceback.format_exc(),"MapStats",Qgis.MessageLevel.Warning)
        self.status(str(e))
        QMessageBox.warning(self,"MapStats",str(e) or _t("See the QGIS message log."))

    def step(self):
        end=time.monotonic()+.038
        try:
            while self.job is not None and time.monotonic()<end:
                try:
                    self.status(next(self.job))
                except StopIteration as stop:
                    done=self.done
                    self.finish()
                    done(stop.value)
                    return
        except Exception as e:
            self.finish()
            self.error(e)

    def loaded(self,value,desc,crs):
        self.unmark()
        self.clear_analysis()
        self.results,self.shapes=value
        self.description=desc
        self.src_crs=crs
        colors={}
        try:
            if self.poly.currentData()==QUICK:
                self.shapes={_t("Temporary area"):next(iter(self.shapes.values()))}
                for group in self.results.values():
                    group[0].zone=_t("Temporary area")
            else:
                colors=legend_colors(self.project.mapLayer(self.poly.currentData()),self.field.currentData(),
                    bool(self.mode.currentIndex()),self.selected.isChecked())
        except Exception:
            QgsMessageLog.logMessage(traceback.format_exc(),"MapStats")
        self.style_spec=Appearance(self.results,colors)
        self.history=[]
        self.current=None
        self.obs=-1
        with QSignalBlocker(self.var),QSignalBlocker(self.area),QSignalBlocker(self.ref):
            self.var.clear()
            self.area.clear()
            self.ref.clear()
            for key,samples in self.results.items():
                self.var.addItem(self.style_spec.label(samples[0]),key)
            self.area.addItems(list(self.shapes))
            self.ref.addItems(list(self.shapes))
        self.tabs.setTabEnabled(1,True)
        self.tabs.setTabEnabled(2,True)
        self.tabs.setTabEnabled(3,True)
        self.new_search()
        self.change_variable()
        self.load_analysis()
        self.tabs.setCurrentIndex(1)
        self.views.setCurrentIndex(0)
        zones,channels=len(self.shapes),len(self.results)
        self.status(_t("{0} {1} · {2} {3}. Click an outlier to locate it. Click again to cycle through nearby readings.").format(zones, _t('area') if zones == 1 else _t('areas'), channels, _t('variable') if channels == 1 else _t('variables')))

    def change_variable(self,*_):
        if self.var.currentData() not in self.results:
            return
        self.groups=self.results[self.var.currentData()]
        self.chart.load(self.groups,self.style_spec)
        self.summary.setRowCount(len(self.groups))
        for k,s in enumerate(self.groups):
            self.summary_row(k,s)
        self.change_area()

    def summary_row(self,k,s):
        for j,v in enumerate([s.zone]+[s.stats[x] for x in COLUMNS]+[s.missing,s.hidden,s.excluded]):
            self.summary.setItem(k,j,cell(v))

    def change_area(self,*_):
        k=self.area.currentIndex()
        if k<0:
            return
        self.current=s=self.groups[k]
        self.matrix.load([self.results[name][k] for name in self.style_spec.visible()],self.style_spec)
        self.model.load(s)
        self.summary.selectRow(k)
        self.view_changed(self.views.currentIndex())
        self.select(-1)
        self.ref.setCurrentIndex(k)
        self.status(_t("{0}  ·  n = {1}  ·  Median {2}  ·  Mean {3}  ·  SD {4}  ·  NoData/nulls {5}").format(s.zone, s.stats['N'], fmt(s.stats['Median']), fmt(s.stats['Mean']), fmt(s.stats['SD']), s.missing))

    def pick(self,k,i):
        self.area.setCurrentIndex(k)
        self.select(i)

    def appearance(self):
        dialog=StyleDialog(self.style_spec,self)
        if dialog.exec():
            for k in range(self.var.count()):
                self.var.setItemText(k,self.style_spec.items[self.var.itemData(k)]["label"])
            obs=self.obs
            self.change_variable()
            self.select(obs)

    def graph_pick(self,s,i,right):
        # Changing channels must preserve cycling through overlapping outliers.
        state=(self.matrix.last_hit,self.matrix.last_index)
        self.var.setCurrentIndex(self.var.findData(s.channel.name))
        self.area.setCurrentText(s.zone)
        self.matrix.last_hit,self.matrix.last_index=state
        self.select(i)
        if i<0:
            return
        if not right:
            self.locate()
            return
        menu=QMenu(self)
        for action,func in ((_t("Locate on map"),self.locate),(_t("Hide from plot"),lambda:self.review(1)),
                            (_t("Exclude from analysis"),lambda:self.review(2)),(_t("Undo review"),self.undo_review)):
            a=menu.addAction(action)
            a.triggered.connect(lambda checked=False,cb=func:cb())
        a.setEnabled(bool(self.history))
        menu.exec(QCursor.pos())
        menu.deleteLater()

    def read_row(self,index,old):
        if index.isValid():
            self.select(index.row(),False)

    def select(self,i,update_table=True):
        s=self.current
        self.obs=i
        self.chart.mark(s,i)
        self.matrix.mark(s,i)
        self.low.setEnabled(bool(s.stats["N"]))
        self.high.setEnabled(bool(s.stats["N"]))
        self.next_lower.setEnabled(bool(i>=0 and s.stats["N"] and s.v[i]>s.stats["Minimum"]))
        self.next_higher.setEnabled(bool(i>=0 and s.stats["N"] and s.v[i]<s.stats["Maximum"]))
        self.go.setEnabled(i>=0)
        self.hide_btn.setEnabled(i>=0 and int(s.state[i])!=1)
        self.drop_btn.setEnabled(i>=0 and int(s.state[i])!=2)
        self.restore.setEnabled(i>=0 and int(s.state[i])!=0)
        self.undo.setEnabled(bool(self.history))
        if update_table:
            with QSignalBlocker(self.raw.selectionModel()):
                if i>=0:
                    self.raw.selectRow(i)
                    self.raw.scrollTo(self.model.index(i,0))
                else:
                    self.raw.clearSelection()
                    self.raw.setCurrentIndex(self.model.index(-1,0))
        if i>=0:
            name,x,y=s.location(i)
            detail=f"{fmt(s.v[i],10)} {s.channel.unit}  ·  {name}  ·  {fmt(x,12)}, {fmt(y,12)}  ·  {s.channel.crs.authid()}  ·  {STATES[s.state[i]]}"
        else:
            detail=_t("Click a boxplot or choose a row under Area readings.") if len(s.v) else _t("No valid observations.")
        self.detail.setText(detail)
        self.detail.setToolTip(detail)

    def review(self,mode):
        if self.obs<0:
            return
        s=self.current
        self.history.append((self.var.currentIndex(),self.area.currentIndex(),self.obs,int(s.state[self.obs])))
        self.apply_review(mode)

    def apply_review(self,mode):
        self.clear_analysis()
        s=self.current
        prev=s.state[self.obs]
        s.set_state(self.obs,mode)
        self.model.dataChanged.emit(self.model.index(self.obs,0),self.model.index(self.obs,4))
        self.summary_row(self.area.currentIndex(),s)
        self.select(self.obs)
        if s.zone==self.ref.currentText() and (prev==2 or mode==2):
            self.preset(only=s)
        self.status(_t("{0}  ·  Table N {1}  ·  Plot N {2}  ·  Hidden {3}  ·  Excluded {4}  ·  Table median {5}").format(s.zone, s.stats['N'], s.graph['N'], s.hidden, s.excluded, fmt(s.stats['Median'])))

    def undo_review(self):
        if self.history:
            var,k,i,mode=self.history.pop()
            self.var.setCurrentIndex(var)
            self.pick(k,i)
            self.apply_review(mode)

    def extreme(self,high):
        i=self.current.extreme(high)
        if i is not None:
            self.select(i)
            self.locate()

    def step_value(self,higher):
        i=self.current.adjacent(self.obs,higher)
        if i is not None:
            self.select(i)
            self.locate()

    def unmark(self):
        if self.marker is not None:
            self.iface.mapCanvas().scene().removeItem(self.marker)
            self.marker=None

    def locate(self):
        if self.obs<0:
            return
        try:
            s=self.current
            loc,x,y=s.location(self.obs)
            canvas=self.iface.mapCanvas()
            crs=canvas.mapSettings().destinationCrs()
            pt=QgsCoordinateTransform(s.channel.crs,crs,self.project.transformContext()).transform(QgsPointXY(x,y))
            self.unmark()
            canvas.setCenter(pt)
            self.marker=QgsVertexMarker(canvas)
            self.marker.setIconType(QgsVertexMarker.IconType.ICON_CROSS)
            self.marker.setIconSize(27)
            self.marker.setPenWidth(4)
            self.marker.setColor(QColor("#fa2c51"))
            self.marker.setCenter(pt)
            canvas.refresh()
            self.status(_t("Centered on {0} · {1} = {2}. Map scale unchanged.").format(loc, s.channel.label, fmt(s.v[self.obs], 11)))
        except Exception as e:
            self.error(e)

    def export(self):
        kind=self.export_type.currentData()
        single=kind.startswith("single_")
        if single:
            kind=kind[7:]
            if not self.current.graph["N"]:
                self.status(_t("No visible readings for this boxplot. Choose another area or restore a reading."))
                return
        ext="csv" if kind in ("summary","raw") else "xlsx" if kind=="tables" else kind
        base="MapStats_"+kind
        if single:
            def clean(t):
                return re.sub(r'[^\w.-]+', "_", t).strip("_.")[:58]
            base="MapStats_"+clean(self.style_spec.label(self.current))+"_"+clean(self.current.zone)
        filename,_=QFileDialog.getSaveFileName(self,_t("Export"),base+"."+ext,f"{ext.upper()} (*.{ext})")
        if not filename:
            return
        if not filename.lower().endswith("."+ext):
            filename+="."+ext
        if ext in ("png","svg"):
            try:
                plot=self.matrix if self.views.currentIndex()==3 else self.chart
                plot.save(filename,self.current if single else None)
                self.status(_t("Plot saved to ")+filename)
            except Exception as e:
                self.error(e)
        else:
            results,style,idx=self.results,self.style_spec,self.area.currentIndex()
            if single:
                key=self.current.channel.name
                results={key:[self.current]}
                style=Appearance(results,self.style_spec.legend,load=False)
                style.opt=self.style_spec.opt.copy()
                style.items[key]=dict(self.style_spec.items[key],on=True)
                idx=0
            self.start(save(filename,kind,results,self.description,style,idx),lambda p:self.status(_t("File saved to ")+p))

    def preset(self,*_,only=None):
        for i,s in enumerate(getattr(self,"rule_rows",[])):
            if only is not None and s is not only:
                continue
            self.rule_table.setItem(i,1,cell(s.stats["N"]))
            self.rule_table.setItem(i,2,cell(s.stats["Median"]))
            if s.stats["N"]:
                pair=bounds(s,self.method.currentIndex())
            else:
                self.rule_table.item(i,0).setCheckState(OFF)
                pair=(None,None)
            for j,v in enumerate(pair,3):
                entry=cell("" if v is None else fmt(v,8),True)
                if v is not None:
                    entry.setData(ROLE,float(v))
                    entry.setToolTip(_t("Full precision · ")+repr(float(v)).replace(".",DECIMAL))
                self.rule_table.setItem(i,j,entry)

class MapStats:
    def __init__(self,iface):
        self.iface=iface
        self.panel=None

    def initGui(self):
        try:
            from qgis.PyQt.QtGui import QAction
        except ImportError:
            from qgis.PyQt.QtWidgets import QAction
        self.action=QAction(QIcon(os.path.join(os.path.dirname(__file__),"icon.svg")),
                            "MapStats",self.iface.mainWindow())
        self.action.triggered.connect(self.show)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("MapStats",self.action)
        self.action.setToolTip(_t("Open MapStats"))

    def show(self,*_):
        if self.panel is None:
            self.panel=Panel(self.iface)
            self.iface.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea,self.panel)
        self.panel.show()
        self.panel.raise_()
        self.panel.check_position(initial=True)
        self.panel.position_timer.start(180)

    def unload(self):
        if self.panel:
            self.panel.position_timer.stop()
            self.panel.cancel()
            self.panel.clear_sketch()
            self.panel.clear_analysis()
            self.panel.unmark()
            self.project_disconnect()
            self.iface.removeDockWidget(self.panel)
            self.panel.deleteLater()
            self.panel=None
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginMenu("MapStats",self.action)
        self.action.deleteLater()

    def project_disconnect(self):
        QgsProject.instance().cleared.disconnect(self.panel.reset_project)
