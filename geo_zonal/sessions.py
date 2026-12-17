"""Store settings and result snapshots. The user controls when to save the project."""
from .i18n import translate as _t, add_languages, save_language
import json
from datetime import datetime
import numpy as np
from qgis.PyQt.QtCore import QSignalBlocker
from qgis.PyQt.QtGui import QCursor
from qgis.PyQt.QtWidgets import QMenu,QMessageBox,QFileDialog,QInputDialog
from .formulas import Definition,Formula,bind
from .variables import VIRTUAL
from .widgets import ROLE,CHECK,OFF
from .sketch import QUICK
from .report import capture,write_report
from .guide import NAMES

ENTRY=("GeoZonal","/sessions_v1")

def inputs(panel):
    layer=panel.zone_layer()
    return dict(poly=panel.poly.currentData(),field=panel.field.currentData(),mode=panel.mode.currentIndex(),
                selection=sorted(layer.selectedFeatureIds()) if layer and panel.selected.isChecked() else None,
                variables=[[list(it.data(0,ROLE)),it.text(2),it.checkState(0)==CHECK] for it in panel.leaves
                           if it.checkState(0)==CHECK or it.text(2)],
                formulas=[dict(name=d.name,text=d.formula.text,epsilon=d.formula.epsilon,
                        refs={k:list(v) for k,v in d.refs.items()},unit=d.unit,
                        adjustment=d.adjustment,target=d.target,letters=d.letters)
                          for d in panel.definitions.values()])

def choose(combo,value,by_text=False):
    i=combo.findText(value) if by_text else combo.findData(value)
    if i<0:
        raise ValueError(_t("Saved option unavailable. Check sources and labels. ")+str(value))
    combo.setCurrentIndex(i)

def save_search(panel):
    cfg=panel.settings_search().copy()
    if cfg["base"] is not None:
        cfg["base"]=cfg["base"].name
    return dict(source=panel.source.currentData(),ref=panel.ref.currentText(),cfg=cfg,
                combos=[c.currentIndex() for c in (panel.algorithm,panel.method,panel.limit_type)],
                numbers=[c.value() for c in (panel.percentile,panel.dist_cut,panel.minimum)],
                flags=[c.isChecked() for c in (panel.omit,panel.view,panel.surface)],
                rules={s.channel.name:[panel.rule_table.item(i,0).checkState()==CHECK,
                       *[panel.rule_table.item(i,j).text() for j in (3,4)]]
                       for i,s in enumerate(panel.rule_rows)})

def restore_search(panel,state):
    choose(panel.source,state["source"])
    choose(panel.ref,state["ref"],True)
    for control,v in zip((panel.algorithm,panel.method,panel.limit_type),state["combos"]):
        control.setCurrentIndex(v)
    for control,v in zip((panel.percentile,panel.dist_cut,panel.minimum),state["numbers"]):
        control.setValue(v)
    for control,v in zip((panel.omit,panel.view,panel.surface),state["flags"]):
        control.setChecked(v)
    cfg=state["cfg"].copy()
    if cfg["base"] is not None:
        cfg["base"]=panel.results[cfg["base"]][0].channel
    panel.settings_search().update(cfg)
    panel.sync_config()
    for i,s in enumerate(panel.rule_rows):
        selected,lo,hi=state["rules"][s.channel.name]
        panel.rule_table.item(i,0).setCheckState(CHECK if selected and s.stats["N"] else OFF)
        for j,value in enumerate([lo,hi],3):
            panel.rule_table.item(i,j).setText(value)

def channel_keys(panel):
    """Link display names to the layer ID, field/band and source type."""
    keys={}
    for name,group in panel.results.items():
        channel=group[0].channel
        if channel.calc:
            keys[name]=[VIRTUAL,channel.key,False]
        else:
            keys[name]=[channel.layer.id(),channel.key,channel.raster]
    return keys


def localize_record(panel,record):
    """Resolve recorded names by source ID without editing the saved snapshot."""
    if "channels" not in record:
        return record
    current={tuple(key):name for name,key in channel_keys(panel).items()}
    names={name:current.get(tuple(key),name) for name,key in record["channels"].items()}
    def label(name):
        return names.get(name,name)
    copy=dict(record,var=label(record["var"]),
              reviews=[[label(row[0]),*row[1:]] for row in record["reviews"]])
    if record["page"]==3:
        a=record["analysis"]
        copy["analysis"]=dict(a,x=label(a["x"]),y=label(a["y"]),keys=[label(k) for k in a["keys"]])
    if record["page"]==2:
        search=record["search"]
        copy["search"]=dict(search,cfg=dict(search["cfg"],base=label(search["cfg"]["base"])),
                            rules={label(k):v for k,v in search["rules"].items()})
    return copy


def collect_reviews(panel):
    rows=[]
    for name,group in panel.results.items():
        for s in group:
            for i in np.flatnonzero(s.state):
                rows.append([name,s.zone,int(i),int(s.state[i]),int(s.ids[i]),*s.record(i)])
    return rows

def replay_reviews(panel,rows):
    zones=list(panel.shapes)
    pending=[]
    for name,zone,i,mode,fid,*record in rows:
        s=panel.results[name][zones.index(zone)]
        # Raster locations have localized row prefixes. Compare their
        # stable cell ID, coordinates and value instead of the display label.
        actual=s.record(i) if 0<=i<len(s.v) else None
        if s.channel.raster and actual and len(record)==4:
            row,column=divmod(int(s.ids[i]),s.channel.grid.nx)
            if record[1] in (f"L{row+1} C{column+1}",f"R{row+1} C{column+1}"):
                record[1]=actual[1]
        if not (mode in (1,2) and actual==record and int(s.ids[i])==fid):
            raise ValueError(_t("Readings have changed. Check the data before restoring the saved review."))
        pending.append((s,i,mode))
    touched=set()
    for s,i,mode in pending:
        s.state[i]=mode
        touched.add(s)
        panel.history.append((panel.var.findData(s.channel.name),zones.index(s.zone),i,0))
    for s in touched:
        s.recalculate()
    if touched:
        panel.change_variable()
        panel.build_rules()

def plain(v):
    if isinstance(v,np.generic):
        return v.item()
    raise TypeError(_t("Unexpected report value. ")+type(v).__name__)

class Sessions:
    def read_sessions(self):
        raw,ok=self.project.readEntry(*ENTRY,"{}")
        records=json.loads(raw) if ok else {}
        if not isinstance(records,dict):
            raise ValueError(_t("Invalid MapStats settings in this project."))
        return records

    def store_sessions(self,records):
        raw=json.dumps(records,ensure_ascii=False,allow_nan=False,default=plain,separators=(",",":"))
        if not self.project.writeEntry(*ENTRY,raw):
            raise ValueError(_t("Could not write settings to the project."))
        self.project.setDirty(True)
        self.status(_t("Save the QGIS project (Ctrl+S) to keep this change."))

    def session_record(self):
        page=self.tabs.currentIndex()
        state=inputs(self) if page==0 else self.last_inputs
        if state["poly"] in (QUICK,None):
            raise ValueError(_t("Select a polygon layer to save settings. For temporary areas, export a report."))
        record=dict(inputs=state,page=page)
        if page:
            record.update(var=self.var.currentData(),area=self.area.currentText(),channels=channel_keys(self),
                          reviews=collect_reviews(self),view=self.views.currentIndex())
        if page==2:
            record["search"]=save_search(self)
        if page==3:
            if not self.analysis_result:
                raise ValueError(_t("Run the analysis before saving it."))
            record["analysis"]=dict(mode=self.ana.currentIndex(),zone=self.a_zone.currentText(),
                    all_areas=self.a_zone.currentData()==-1,
                    x=self.a_x.currentData(),y=self.a_y.currentData(),keys=self.analysis_keys[self.group_key()].copy(),
                    other=self.other_zone.currentText(),neighbor=self.neighbor.currentText(),
                    whole=self.neighbor.currentData() is None,
                    corr=self.corr_type.currentText(),display=self.presentation.currentIndex(),
                    segment=self.segment.currentIndex(),tab=self.a_tabs.currentIndex(),
                    values=[c.value() for c in (self.a_count,self.a_width,self.length,self.minobs,self.smoothing)])
        if page in (1,3):
            record["report"]=capture(self)
        return record

    def restore_record(self,record):
        state=record["inputs"]
        layer=self.project.mapLayer(state["poly"])
        if not layer or not layer.isValid():
            raise ValueError(_t("The saved polygon layer is missing."))
        if state["field"] and layer.fields().indexFromName(state["field"])<0:
            raise ValueError(_t("Missing unit field. ")+state["field"])
        if state["selection"] is not None and sorted(layer.selectedFeatureIds())!=state["selection"]:
            raise ValueError(_t("The polygon selection changed. Select the same FIDs before restoring. ")+
                             ", ".join(map(str,state["selection"][:30])))
        defs={}
        for f in state["formulas"]:
            d=Definition(f["name"],Formula(f["text"],f["epsilon"]),{k:tuple(v) for k,v in f["refs"].items()},
                         f["unit"],f["adjustment"],f["target"],f["letters"])
            if set(d.refs)!=d.formula.names:
                raise ValueError(_t("The expression and its inputs do not match."))
            bind(d,self.project)
            defs[d.name]=d
        self.refresh()
        available={it.data(0,ROLE) for it in self.leaves if it.data(0,ROLE)[0]!=VIRTUAL}
        available.update((VIRTUAL,key,False) for key in defs)
        marked={tuple(ref):(unit,checked) for ref,unit,checked in state["variables"]}
        if not set(marked).issubset(available):
            raise ValueError(_t("Some saved channels are missing. Check layers and fields."))
        self.definitions=defs
        self.refresh()
        self.filter.clear()
        self.tabs.setCurrentIndex(0)
        choose(self.poly,state["poly"])
        self.mode.setCurrentIndex(state["mode"])
        choose(self.field,state["field"])
        self.selected.setChecked(state["selection"] is not None)
        with QSignalBlocker(self.tree):
            for it in self.leaves:
                unit,checked=marked.get(it.data(0,ROLE),("",False))
                it.setText(2,unit)
                it.setCheckState(0,CHECK if checked else OFF)
                if checked:
                    it.parent().setExpanded(True)
        self.item_changed()
        if record["page"]:
            self.calculate(after=lambda:self.restore_analysis(record),confirmed=True)
        else:
            self.status(_t("Settings restored. Check the channels and calculate statistics."))

    def restore_analysis(self,record):
        record=localize_record(self,record)
        replay_reviews(self,record["reviews"])
        choose(self.var,record["var"])
        choose(self.area,record["area"],True)
        self.views.setCurrentIndex(record["view"])
        self.tabs.setCurrentIndex(record["page"])
        if record["page"]==2:
            restore_search(self,record["search"])
            self.status(_t("Check the limits and extent before searching. Output layers were not recreated."))
        if record["page"]!=3:
            return
        s=record["analysis"]
        mode=s["mode"]
        if mode not in range(len(NAMES)):
            raise ValueError(_t("Method unavailable in this version."))
        self.ana.setCurrentIndex(mode)
        self.setup_analysis()
        if mode not in (3,4,15):
            if mode==1 and s.get("all_areas",s["zone"] in ("Todas as áreas","All areas")):
                choose(self.a_zone,-1)
            else:
                choose(self.a_zone,s["zone"],True)
        if mode in (0,1,6,9):
            choose(self.a_x,s["x"])
        else:
            if not s["keys"] or not set(s["keys"]).issubset(self.results):
                raise ValueError(_t("Channel names have changed. Review the analysis."))
            self.analysis_keys[self.group_key()]=s["keys"]
            self.custom_keys.add(self.group_key())
            self.keys_note()
        if mode in (1,9):
            choose(self.a_y,s["y"])
        if mode==6:
            if s.get("whole",s["neighbor"] in ("Todo o perímetro","Entire perimeter")):
                self.neighbor.setCurrentIndex(0)
            else:
                choose(self.neighbor,s["neighbor"],True)
        if mode==12:
            choose(self.other_zone,s["other"],True)
        choose(self.corr_type,s["corr"],True)
        for c,v in zip((self.a_count,self.a_width,self.length,self.minobs,self.smoothing),s["values"]):
            c.setValue(v)
        def ready(data):
            self.analysis_ready(data)
            if mode in (6,8):
                self.presentation.setCurrentIndex(s["display"])
                if mode==6 and 0<s["segment"]<self.segment.count() and s["display"]==0:
                    self.segment.setCurrentIndex(s["segment"])
            self.a_tabs.setCurrentIndex(s["tab"])
        self.start(self.compute_analysis(),ready)

    def project_menu(self):
        if self.job:
            self.status(_t("Wait for the calculation or click Cancel."))
            return
        try:
            records=self.read_sessions()
            reports=[(name,rec["report"]) for name,rec in records.items() if "report" in rec]
            menu=QMenu(self)
            save=menu.addAction(_t("Save analysis to project…") if self.tabs.currentIndex() in (1,3) else _t("Save settings to project…"))
            restore=menu.addAction(_t("Restore from project…"))
            restore.setEnabled(bool(records))
            menu.addSeparator()
            single=menu.addAction(_t("Export current HTML report…"))
            single.setEnabled(self.tabs.currentIndex()==1 or (self.tabs.currentIndex()==3 and bool(self.analysis_result)))
            many=menu.addAction(_t("Export saved analyses to HTML…"))
            many.setEnabled(bool(reports))
            menu.addSeparator()
            remove=menu.addAction(_t("Remove from project…"))
            remove.setEnabled(bool(records))
            menu.addSeparator()
            languages=add_languages(menu)
            action=menu.exec(QCursor.pos())
            menu.deleteLater()
            if not action:
                return
            if action in languages:
                save_language(self,languages[action])
                return
            if action==save:
                default=self.ana.currentText() if self.tabs.currentIndex()==3 else self.tabs.tabText(self.tabs.currentIndex()).strip()
                name,ok=QInputDialog.getText(self,_t("MapStats · save"),_t("Name this entry, then save the QGIS project with Ctrl+S."),
                    text=default+" · "+datetime.now().strftime("%d/%m %H:%M"))
                name=name.strip()
                if not ok or not name:
                    return
                if name in records and QMessageBox.question(self,"MapStats",_t("Replace entry «")+name+"»?")!=QMessageBox.StandardButton.Yes:
                    return
                records[name]=self.session_record()
                self.store_sessions(records)
            elif action in (restore,remove):
                name,ok=QInputDialog.getItem(self,"MapStats",_t("Saved entry"),list(records),0,False)
                if not ok:
                    return
                if action==remove:
                    if QMessageBox.question(self,"MapStats",_t("Remove «")+name+_t("» from the project?"))==QMessageBox.StandardButton.Yes:
                        del records[name]
                        self.store_sessions(records)
                else:
                    msg=_t("Replace the current formulas and settings?")
                    if records[name]["page"]:
                        msg+=_t(" Results will be recalculated from current layers and the current review will be replaced.")
                    if QMessageBox.question(self,_t("Restore"),msg)==QMessageBox.StandardButton.Yes:
                        self.restore_record(records[name])
            else:
                path,_=QFileDialog.getSaveFileName(self,_t("Local report"),"MapStats.html","HTML (*.html)")
                if path:
                    if not path.lower().endswith(".html"):
                        path+=".html"
                    write_report(path,[(_t("Current analysis"),capture(self))] if action==single else reports)
                    self.status(_t("Report saved to ")+path)
        except Exception as exc:
            self.error(exc)
