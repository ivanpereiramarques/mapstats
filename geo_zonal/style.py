"""Shared settings for the panel, figures and exports."""
from .i18n import translate as _t
import json
import re
from qgis.PyQt.QtCore import Qt,QSettings
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QDialog,QVBoxLayout,QColorDialog,QCheckBox,QSpinBox,
    QComboBox,QDialogButtonBox,QLabel,QDoubleSpinBox,QHeaderView)
from qgis.core import QgsRenderContext,QgsExpressionContextUtils,NULL
from .widgets import table,cell,button,row,CHECK,OFF,STRETCH

PALETTE=["#c92632","#159347","#2258cd","#000000","#107c80","#774891","#bc651d"]
NAMES=[r"k|kperc|potassium|pot[aá]ssio",r"eth|th|thorium|t[oó]rio",r"eu|u|uranium|ur[aâ]nio",r"ct|tc|total|total count|contagem total|dose"]
STYLE_KEY="GeoZonal/v2/appearance"
DEFAULTS=dict(palette=0,columns=4,opacity=55,weight=1.5,outline="#253b4a",mean=False,
              median=True,outliers=True,vertical=True,compare_vertical=False,custom_edge=False)
def gamma_index(name):
    # Prefer the field or band over the layer name.
    for part in reversed(name.split(" · ")):
        for i,p in enumerate(NAMES):
            if re.search(r"(?<![a-z0-9])(?:"+p+r")(?![a-z0-9])",part.lower()):
                return i
    return 4

def legend_colors(layer,field,grouped,selected):
    colors={}
    renderer=layer.renderer()
    if not renderer:
        return colors
    ctx=QgsRenderContext()
    ctx.expressionContext().appendScopes(QgsExpressionContextUtils.globalProjectLayerScopes(layer))
    renderer=renderer.clone()
    renderer.startRender(ctx,layer.fields())
    try:
        for f in layer.getSelectedFeatures() if selected else layer.getFeatures():
            value=f[field] if field else None
            val="" if value is None or value==NULL else str(value).strip()
            key=val if grouped else (val+" · " if val else "")+f"FID {f.id()}"
            if key not in colors:
                ctx.expressionContext().setFeature(f)
                sym=renderer.symbolForFeature(f,ctx)
                if sym:
                    colors[key]=sym.color().name()
    finally:
        renderer.stopRender(ctx)
    return colors

def _saved_appearance():
    """Read the optional layout, falling back to defaults for malformed settings."""
    raw = QSettings().value(STYLE_KEY, "{}")
    try:
        config = json.loads(raw)
    except (TypeError, ValueError, RecursionError):
        return {}
    if not isinstance(config, dict) or not isinstance(config.get("opt", {}), dict):
        return {}
    items = config.get("items", {})
    order = config.get("order", [])
    if not isinstance(items, dict) or not all(isinstance(v, dict) for v in items.values()):
        return {}
    if not isinstance(order, list) or not all(isinstance(k, str) for k in order):
        return {}
    return config


class Appearance:
    def __init__(self,results,legend=None,load=True):
        config = _saved_appearance() if load else {}
        self.legend=legend or {}
        self.opt={**DEFAULTS,**config.get("opt",{})}
        self.items={}
        for name,ss in results.items():
            self.items[name]={"label":ss[0].channel.label,"color":PALETTE[gamma_index(name)],"on":True,
                              **config.get("items",{}).get(name,{})}
        self.order=[n for n in config.get("order",[]) if n in results]
        def channel_order(name):
            ch=results[name][0].channel
            return (not ch.raster, "" if ch.raster else name.split(" · ")[0], gamma_index(name))
        self.order.extend(sorted([n for n in results if n not in self.order],key=channel_order))
        if not self.visible():
            for item in self.items.values():
                item["on"]=True

    def visible(self):
        return [k for k in self.order if self.items[k]["on"]]

    def label(self,s):
        return self.items[s.channel.name]["label"]

    def color(self,s):
        k=s.channel.name
        p=self.opt["palette"]
        if p==1:
            return "#3b4246"
        if p==2:
            return self.legend.get(s.zone,"#197d7b")
        return self.items[k]["color"] if p==3 else PALETTE[gamma_index(k)]

    def edge(self,s):
        return self.opt["outline"] if self.opt["custom_edge"] else QColor(self.color(s)).darker(132).name()

    def remember(self):
        QSettings().setValue(STYLE_KEY,json.dumps(dict(opt=self.opt,order=self.order,items=self.items)))

def paint_button(b,color):
    b.setText(color)
    c=QColor(color)
    fg="#ffffff" if c.red()*.3+c.green()*.59+c.blue()*.11<150 else "#13262c"
    b.setStyleSheet(f"background:{color};color:{fg};border:1px solid #81929a;padding:3px;border-radius:3px;")

class StyleDialog(QDialog):
    def __init__(self,style,parent):
        super().__init__(parent)
        self.setWindowTitle(_t("MapStats · layout and appearance"))
        self.resize(835,535)
        self.style=style
        self.order=list(style.order)
        self.items={k:v.copy() for k,v in style.items.items()}
        o=style.opt
        layout=QVBoxLayout(self)
        self.pal=QComboBox()
        self.pal.addItems([_t("Gamma RGB + black TC"),_t("Monochrome"),_t("Polygon legend"),_t("Custom colors")])
        self.pal.setCurrentIndex(o["palette"])
        self.columns=QSpinBox()
        self.columns.setRange(1,12)
        self.columns.setValue(o["columns"])
        row(layout,_t("Colors"),self.pal,None,_t("Plots per row"),self.columns)
        layout.addWidget(QLabel(_t("Select channels for the layout and Excel charts. Tables keep all variables.")))
        self.list=table([_t("Channel"),_t("Title and unit"),_t("Custom color")])
        self.list.horizontalHeader().setSectionResizeMode(0,STRETCH)
        self.list.horizontalHeader().setSectionResizeMode(1,STRETCH)
        self.list.setSelectionBehavior(self.list.SelectionBehavior.SelectItems)
        self.list.setRowCount(len(self.order))
        self.list.verticalHeader().setDefaultSectionSize(31)
        layout.addWidget(self.list)
        self.populate()
        row(layout,button(_t("Move up"),lambda:self.move(-1)),button(_t("Move down"),lambda:self.move(1)),
            button(_t("Select all channels"),lambda:self.check_all(CHECK)),button(_t("None"),lambda:self.check_all(OFF)),None,
            button(_t("Restore RGB colors"),self.rgb))
        self.opacity=QSpinBox()
        self.opacity.setRange(0,100)
        self.opacity.setSuffix(" %")
        self.opacity.setValue(o["opacity"])
        self.width=QDoubleSpinBox()
        self.width.setRange(.5,5)
        self.width.setSingleStep(.5)
        self.width.setValue(o["weight"])
        self.edge=QCheckBox(_t("Fixed outline"))
        self.edge.setChecked(o["custom_edge"])
        self.edge_btn=button("",self.pick_edge)
        paint_button(self.edge_btn,o["outline"])
        row(layout,_t("Opacity"),self.opacity,_t("Line width"),self.width,None,self.edge,self.edge_btn)
        self.checks={}
        for name,title in [("mean",_t("Mean")),("median",_t("Median")),("outliers",_t("Outliers")),
                           ("vertical",_t("Vertical layout")),("compare_vertical",_t("Vertical comparison"))]:
            c=QCheckBox(title)
            c.setChecked(o[name])
            self.checks[name]=c
        row(layout,*self.checks.values())
        helptext=QLabel(_t("Excel uses editable vertical XY series in channel or area colors. Orientation, fill and fixed outlines apply to QGIS, PNG and SVG."))
        helptext.setWordWrap(True)
        layout.addWidget(helptext)
        self.keep=QCheckBox(_t("Remember preferences in this QGIS profile"))
        self.keep.setChecked(True)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        row(layout,self.keep,None,buttons)

    def populate(self):
        for i,k in enumerate(self.order):
            item=cell(k)
            item.setCheckState(CHECK if self.items[k]["on"] else OFF)
            self.list.setItem(i,0,item)
            self.list.setItem(i,1,cell(self.items[k]["label"],True))
            b=button("",lambda idx=i:self.pick_color(idx))
            paint_button(b,self.items[k]["color"])
            self.list.setCellWidget(i,2,b)

    def check_all(self,state):
        for i in range(len(self.order)):
            self.list.item(i,0).setCheckState(state)

    def collect(self):
        for i,k in enumerate(self.order):
            self.items[k].update(label=self.list.item(i,1).text().strip() or k,
                                 on=self.list.item(i,0).checkState()==CHECK)

    def move(self,delta):
        i=self.list.currentRow()
        j=i+delta
        if i>=0 and 0<=j<len(self.order):
            self.collect()
            self.order[i],self.order[j]=self.order[j],self.order[i]
            self.populate()
            self.list.setCurrentCell(j,0)

    def pick_edge(self):
        c=QColorDialog.getColor(QColor(self.edge_btn.text()),self)
        if c.isValid():
            paint_button(self.edge_btn,c.name())
            self.edge.setChecked(True)

    def pick_color(self,i):
        k=self.order[i]
        c=QColorDialog.getColor(QColor(self.items[k]["color"]),self)
        if c.isValid():
            self.items[k]["color"]=c.name()
            paint_button(self.list.cellWidget(i,2),c.name())
            self.pal.setCurrentIndex(3)

    def rgb(self):
        self.collect()
        for k in self.order:
            self.items[k]["color"]=PALETTE[gamma_index(k)]
        self.pal.setCurrentIndex(0)
        self.populate()

    def accept(self):
        self.collect()
        if not any(v["on"] for v in self.items.values()):
            from qgis.PyQt.QtWidgets import QMessageBox
            QMessageBox.information(self,_t("Layout"),_t("Select at least one channel."))
            return
        self.style.items=self.items
        self.style.order=self.order
        self.style.opt.update(palette=self.pal.currentIndex(),columns=self.columns.value(),
            opacity=self.opacity.value(),weight=self.width.value(),custom_edge=self.edge.isChecked(),
            outline=self.edge_btn.text(),**{key:c.isChecked() for key,c in self.checks.items()})
        if self.keep.isChecked():
            self.style.remember()
        super().accept()
