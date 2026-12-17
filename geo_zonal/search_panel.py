"""Shared controls for comparing point and raster targets."""
from .i18n import translate as _t
import math
from qgis.PyQt.QtCore import QSignalBlocker,Qt
from qgis.PyQt.QtWidgets import (QComboBox,QCheckBox,QLabel,QDoubleSpinBox,QSpinBox,
    QDialog,QDialogButtonBox,QFormLayout,QVBoxLayout,QLineEdit)
from .widgets import row,button,table,cell,CHECK,OFF,STRETCH,ROLE
from .stats import bounds
from .plot import fmt
from .distance import METHODS
from . import raster_search,point_search

def picker(width=13):
    c=QComboBox()
    c.setMinimumContentsLength(width)
    c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    return c

def number(v,minimum=0.,maximum=1e9,decimals=2):
    b=QDoubleSpinBox()
    b.setDecimals(decimals)
    b.setRange(minimum,maximum)
    b.setValue(v)
    return b

class SearchPanel:
    def similar(self):
        lay=self.page(_t("3   Similar areas"))
        self.ref=picker()
        self.source=picker(18)
        self.algorithm=picker(22)
        self.algorithm.addItems(METHODS)
        self.source.currentIndexChanged.connect(self.switch_source)
        self.algorithm.currentIndexChanged.connect(self.search_mode)
        self.ref.currentIndexChanged.connect(self.build_rules)
        row(lay,_t("Reference"),(self.ref,2),_t("Source"),(self.source,2),_t("Criterion"),(self.algorithm,2))
        self.method=picker(16)
        self.method.addItems([_t("P05 to P95"),_t("Q1 to Q3"),_t("Mean ± 1 SD"),_t("Minimum to maximum")])
        self.fill_button=button(_t("Fill limits"),self.preset)
        self.range_hint=QLabel(_t("Double-click to edit ranges. All selected channels must meet their limits."))
        self.range_hint.setWordWrap(True)
        self.limit_label=QLabel(_t("Distance cutoff"))
        self.limit_type=picker(20)
        self.limit_type.addItems([_t("Reference percentile"),_t("Maximum value")])
        self.limit_type.currentIndexChanged.connect(self.toggle_cut)
        self.percentile=number(95,.01,100)
        self.percentile.setPrefix("P ")
        self.dist_cut=number(2,0,1e9,6)
        self.dist_help=QLabel(_t("Smaller distances indicate greater similarity. Only complete readings are used."))
        self.dist_help.setWordWrap(True)
        row(lay,self.method,self.fill_button,(self.range_hint,1),self.limit_label,
            self.limit_type,self.percentile,self.dist_cut,(self.dist_help,1))
        self.rule_table=table([_t("Channel"),"N",_t("Median"),_t("Lower limit"),_t("Upper limit")])
        for i in (0,3,4):
            self.rule_table.horizontalHeader().setSectionResizeMode(i,STRETCH)
        self.rule_table.setShowGrid(True)
        self.rule_table.setMinimumHeight(90)
        lay.addWidget(self.rule_table,1)
        self.view=QCheckBox(_t("Visible extent only"))
        self.omit=QCheckBox(_t("Exclude reference"))
        self.omit.setChecked(False)
        self.omit.setToolTip(_t("By default the search includes the reference polygons. Select this to search only outside them."))
        self.surface=QCheckBox(_t("Distance raster"))
        self.minimum=QSpinBox()
        self.minimum.setRange(1,1000000000)
        self.minimum.setValue(4)
        self.minlabel=QLabel(_t("Min. cells"))
        self.advanced=button(_t("Grid and alignment…"),self.options)
        self.config=QLabel()
        self.config.setWordWrap(True)
        row(lay,self.advanced,(self.config,1),button(_t("How to interpret"),lambda:self.explain(True)),
            button(_t("Match (%)"),lambda:self.make_targets(True),
            _t("Compare the reference area, its surroundings and each zone using valid data before filtering patches.")))
        self.run_button=button(_t("Create polygons"),self.make_targets,primary=True)
        row(lay,self.view,self.omit,self.surface,None,self.minlabel,self.minimum,self.run_button)
        self.method.currentIndexChanged.connect(self.preset)
        self.tabs.currentChanged.connect(self.page_changed)
        self.rule_rows=[]
        self.configs={}
        self.search_mode()

    def new_search(self):
        self.configs={}
        with QSignalBlocker(self.source):
            self.source.clear()
            if any(ss[0].channel.raster for ss in self.results.values()):
                self.source.addItem("Rasters",None)
            for ss in self.results.values():
                ch=ss[0].channel
                if not ch.raster and self.source.findData(ch.layer.id())<0:
                    self.source.addItem(_t("Points · ")+ch.layer.name(),ch.layer.id())
        self.switch_source()

    def toggle_cut(self,*_):
        enabled=self.algorithm.currentIndex()>0
        self.percentile.setVisible(enabled and not self.limit_type.currentIndex())
        self.dist_cut.setVisible(enabled and bool(self.limit_type.currentIndex()))

    def search_mode(self,*_):
        dist=self.algorithm.currentIndex()>0
        for ctrl in (self.method,self.fill_button,self.range_hint):
            ctrl.setVisible(not dist)
        for ctrl in (self.limit_label,self.limit_type,self.dist_help):
            ctrl.setVisible(dist)
        for k in (3,4):
            self.rule_table.setColumnHidden(k,dist)
        self.toggle_cut()
        self.sync_config()

    def switch_source(self,*_):
        point=bool(self.source.currentData())
        self.advanced.setText(_t("Lines and grouping…") if point else _t("Grid and alignment…"))
        self.minlabel.setText(_t("Min. points") if point else _t("Min. cells"))
        self.run_button.setText(_t("Find points and targets") if point else _t("Create polygons"))
        self.surface.setText(_t("Interpolate distance (IDW)") if point else _t("Distance raster"))
        self.surface.setChecked(False)
        self.build_rules()
        self.sync_config()

    def settings_search(self):
        return self.configs.setdefault(self.source.currentData(),dict(resampling=0,pixel=0.,base=None,
             line=None,link=500.,minlines=1,weight=0.,idw_pixel=100.))

    def sync_config(self):
        cfg=self.settings_search()
        if self.source.currentData():
            lines=_t(" · min. {0} in {1}").format(cfg['minlines'], cfg['line']) if cfg["line"] else ""
            label=_t("{0:g} m neighborhood{1}").format(cfg['link'], lines)
            if self.algorithm.currentIndex() and cfg["weight"]:
                label+=_t(" · weight by {0:g} m cells").format(cfg['weight'])
        else:
            base=cfg["base"]
            unit=_t(" · step {0:g}").format(cfg['pixel']) if cfg['pixel'] else ""
            label="{0} · {1}{2}".format(raster_search.RESAMPLING[cfg['resampling']], base.name if base else _t('coarsest grid'), unit)
        self.config.setText(label)

    def options(self):
        if not self.rule_rows:
            return
        cfg=self.settings_search()
        dialog=QDialog(self)
        dialog.setWindowTitle(_t("MapStats · search settings"))
        dialog.setMinimumWidth(485)
        layout=QVBoxLayout(dialog)
        form=QFormLayout()
        layout.addLayout(form)
        if self.source.currentData():
            layer=self.rule_rows[0].channel.layer
            line=picker(22)
            line.addItem(_t("No line field"),None)
            for f in layer.fields():
                line.addItem(f.name(),f.name())
            line.setCurrentIndex(max(0,line.findData(cfg["line"])))
            form.addRow(_t("Flight line ID"),line)
            count=QSpinBox()
            count.setRange(1,100000)
            count.setValue(cfg["minlines"])
            form.addRow(_t("Minimum distinct lines"),count)
            link=number(cfg["link"],.01)
            form.addRow(_t("Link distance (m)"),link)
            weight=number(cfg["weight"])
            weight.setSpecialValueText(_t("Equal weight per reading"))
            form.addRow(_t("Weight fit by cell (m)"),weight)
            pixel=number(cfg["idw_pixel"],.01)
            form.addRow(_t("IDW raster cell size (m)"),pixel)
            helptext=(_t("The link distance is the largest gap between neighbors. The outline uses half that distance around each reading. Cell weighting gives each occupied cell the same total weight in the distance model. IDW uses up to eight neighbors within the link distance and leaves input points unchanged."))
        else:
            bases=picker(26)
            bases.addItem(_t("Automatic · largest pixel"),None)
            for i,s in enumerate(self.rule_rows):
                bases.addItem(s.channel.label,i)
                if cfg["base"] is s.channel:
                    bases.setCurrentIndex(i+1)
            form.addRow(_t("Reference grid"),bases)
            how=picker(24)
            how.addItems(raster_search.RESAMPLING)
            how.setCurrentIndex(cfg["resampling"])
            form.addRow(_t("Resampling"),how)
            pixel=number(cfg["pixel"],0,1e9,8)
            pixel.setSpecialValueText(_t("Reference resolution"))
            form.addRow(_t("Square cell (CRS units)"),pixel)
            helptext=(_t("The search uses the intersection of the grids and the origin and CRS of the reference raster. Choose an area-weighted average to aggregate smaller cells. Individual statistics use each raster’s original grid."))
        note=QLabel(helptext)
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec():
            if self.source.currentData():
                cfg.update(line=line.currentData(),link=link.value(),
                    minlines=count.value() if line.currentData() else 1,weight=weight.value(),idw_pixel=pixel.value())
            else:
                k=bases.currentData()
                cfg.update(base=None if k is None else self.rule_rows[k].channel,
                           resampling=how.currentIndex(),pixel=pixel.value())
            self.sync_config()

    def build_rules(self,*_):
        k=self.ref.currentIndex()
        if k<0 or not self.results:
            return
        sel=self.source.currentData()
        self.rule_rows=[ss[k] for ss in self.results.values() if
                (ss[k].channel.raster and not sel) or
                (not ss[k].channel.raster and sel and ss[k].channel.layer.id()==sel)]
        self.rule_table.setRowCount(len(self.rule_rows))
        for i,s in enumerate(self.rule_rows):
            item=cell(s.channel.label)
            item.setCheckState(CHECK if s.stats["N"] else OFF)
            self.rule_table.setItem(i,0,item)
        self.preset()

    def make_targets(self,report=False):
        try:
            samples,ranges=[],[]
            for i,s in enumerate(self.rule_rows):
                if self.rule_table.item(i,0).checkState()!=CHECK:
                    continue
                pair=[]
                if self.algorithm.currentIndex()==0:
                    for j in (3,4):
                        item=self.rule_table.item(i,j)
                        value=item.text().strip()
                        raw=item.data(ROLE)
                        try:
                            pair.append(raw if raw is not None and value==fmt(raw,8) else float(value.replace(",",".")))
                        except ValueError:
                            raise ValueError(_t("Check limits for ")+s.channel.label)
                else:
                    pair=[0,0]
                samples.append(s)
                ranges.append(pair)
            if not samples:
                raise ValueError(_t("Select at least one channel."))
            label=self.ref.currentText()
            view=None
            if self.view.isChecked():
                canvas=self.iface.mapCanvas()
                view=canvas.extent(),canvas.mapSettings().destinationCrs()
            opts=dict(self.settings_search(),kind=self.algorithm.currentIndex(),percentile=self.percentile.value(),
                      cut=self.dist_cut.value() if self.limit_type.currentIndex() else None,view=view,
                      omit=self.omit.isChecked(),minimum=self.minimum.value(),surface=self.surface.isChecked(),context=self.description)
            if opts["base"] is not None and not any(opts["base"] is s.channel for s in samples):
                raise ValueError(_t("Select the reference raster or choose the automatic grid."))
            module=raster_search if samples[0].channel.raster else point_search
            if report:
                opts.update(report=self.shapes,omit=False,surface=False)
            self.start(module.run(samples,ranges,label,self.shapes[label],self.src_crs,opts),
                       self.show_coverage if report else self.targets_ready)
        except Exception as e:
            self.error(e)

    def targets_ready(self,result):
        layers,msg=result
        for layer in layers:
            self.project.addMapLayer(layer)
        self.status((_t("Temporary results · ") if layers else _t("No patches · "))+msg)
