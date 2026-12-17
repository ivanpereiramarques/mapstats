"""Teste de integração com PyQGIS em processo separado e dados sintéticos."""
import os,sys,tempfile,traceback
from pathlib import Path
os.environ["QT_QPA_PLATFORM"]="offscreen"
os.environ["OPENBLAS_NUM_THREADS"]="1"
scratch=tempfile.TemporaryDirectory()
out=Path(scratch.name)
os.environ["MPLCONFIGDIR"]=str(out/"mpl")
from qgis.core import (QgsApplication,QgsProject,QgsVectorLayer,QgsFeature,QgsGeometry,QgsPointXY,
    QgsRasterLayer,QgsCoordinateReferenceSystem,Qgis)
from qgis.PyQt.QtWidgets import QMainWindow,QComboBox,QLineEdit,QPushButton
from qgis.PyQt.QtCore import QTimer
from qgis.gui import QgsMapCanvas
import numpy as np
from geo_zonal.i18n import translate as _t, ENGLISH, LANGUAGE
print("MapStats language",LANGUAGE,flush=True)
from osgeo import gdal,osr

def drain(gen):
    while True:
        try:
            next(gen)
        except StopIteration as exc:
            return exc.value

def test_docking():
    """Janela Qt isolada. Simula uma abertura sem espaço atribuído pelo hospedeiro."""
    from qgis.PyQt.QtCore import Qt,QEventLoop
    from qgis.PyQt.QtWidgets import QApplication,QDockWidget,QLabel
    from geo_zonal.plugin import MapStats
    area=Qt.DockWidgetArea
    def settle():
        loop=QEventLoop()
        QTimer.singleShot(260,loop.quit)
        loop.exec()
    class Host:
        def __init__(self):
            self.win=m=QMainWindow()
            m.setFixedSize(1366,740)
            self.canvas=QgsMapCanvas()
            m.setCentralWidget(self.canvas)
            self.menus=m.menuBar()
            self.menus.addMenu("Projeto")
            self.menus.addMenu("Editar")
            self.tools=[]
            for i in range(4):
                tool=m.addToolBar("Ferramentas "+str(i))
                tool.addAction("Ação "+str(i+1))
                tool.setFixedHeight(39)
                self.tools.append(tool)
                m.addToolBarBreak()
            self.left=QDockWidget("Camadas",m)
            self.left.setWidget(QLabel("Polígonos"))
            self.left.setMinimumWidth(396)
            m.addDockWidget(area.LeftDockWidgetArea,self.left)
            m.statusBar().showMessage("Pronto")
            self.registrations=0
            m.show()
            QApplication.processEvents()
        def mainWindow(self):return self.win
        def mapCanvas(self):return self.canvas
        def activeLayer(self):return None
        def addDockWidget(self,where,panel):
            self.registrations+=1
            panel.show()
            panel.move(0,0)
            assert panel.geometry().intersects(self.menus.geometry())
            assert self.win.dockWidgetArea(panel)==area.NoDockWidgetArea
        def check(self,panel):
            assert self.win.dockWidgetArea(panel)==area.BottomDockWidgetArea
            assert not panel.isFloating() and self.win.rect().contains(panel.geometry())
            assert not any(panel.geometry().intersects(w.geometry())
                           for w in [self.menus,self.canvas,self.left,*self.tools,self.win.statusBar()])
            assert self.registrations==1 and not panel.visibleRegion().isEmpty()
    host=Host()
    plugin=MapStats(host)
    plugin.show()
    p=plugin.panel
    settle()
    host.check(p)
    p.filter.setText("Canal")
    m=host.win
    if os.environ.get("GEO_CHECK"):
        m.grab().save(str(Path(os.environ["GEO_CHECK"])/"dock.png"))
    # Perda do encaixe após o show inicial, antes do fim da restauração.
    m.removeDockWidget(p)
    p.show()
    p.move(0,0)
    settle()
    host.check(p)
    # Uma janela baixa deve permitir acesso às ações sem sobrepor as barras.
    host.left.setMinimumHeight(270)
    host.canvas.setMinimumHeight(260)
    settle()
    host.check(p)
    assert p.tabs.widget(0).widgetResizable()
    if os.environ.get("GEO_CHECK"):
        m.grab().save(str(Path(os.environ["GEO_CHECK"])/"dock_compact.png"))
    host.left.setMinimumHeight(20)
    host.canvas.setMinimumHeight(70)
    # Encaixes manuais e abas vizinhas não devem ser desfeitos pelo temporizador.
    m.addDockWidget(area.RightDockWidgetArea,p)
    plugin.show()
    settle()
    assert m.dockWidgetArea(p)==area.RightDockWidgetArea and not p.isFloating()
    other=QDockWidget("Outra aba",m)
    other.setWidget(QLabel("Outro painel"))
    m.addDockWidget(area.RightDockWidgetArea,other)
    m.tabifyDockWidget(p,other)
    plugin.show()
    other.raise_()
    settle()
    assert not p.isFloating() and other in m.tabifiedDockWidgets(p)
    plugin.show()
    settle()
    assert not p.isFloating() and other in m.tabifiedDockWidgets(p)
    p.setFloating(True)
    p.resize(690,420)
    p.move(38,54)
    QApplication.processEvents()
    position=p.frameGeometry()
    p.hide()
    plugin.show()
    settle()
    assert p.isFloating() and p.frameGeometry().topLeft()==position.topLeft()
    assert plugin.panel is p and p.filter.text()=="Canal"
    assert p.windowTitle()=="MapStats" and p.tabs.tabText(0).strip().endswith("Data" if ENGLISH else "Dados")
    p.move(-5000,-5000)
    plugin.show()
    settle()
    assert p.isFloating() and QApplication.primaryScreen().availableGeometry().contains(p.frameGeometry().center())
    p.hide()
    settle()
    assert p.isHidden()
    plugin.project_disconnect()
    m.close()
    m.deleteLater()
    QApplication.processEvents()
    print("Abertura sem encaixe, tela compacta, abas, painel movido e reabertura OK",flush=True)

def test():
    from geo_zonal.plugin import Panel
    from geo_zonal.learn import QUESTIONS
    assert len(QUESTIONS)==16
    from geo_zonal.populations import compare_gmm,pca,density,silhouette
    from geo_zonal.diagnostics import separation,agreement,neighbors,correlation,auc_reading
    assert ("89 out of 100" if ENGLISH else "89 de cada 100") in auc_reading(["Canal 1",.8909,"B"])
    assert ("area B" if ENGLISH else "área B") in auc_reading(["Canal 1",.8909,"B"])
    assert ("Neither" if ENGLISH else "Nenhuma") in auc_reading(["Canal 1",.5,_t("Tie")])
    assert ("Every" if ENGLISH else "Todos") in auc_reading(["Canal 1",1,"A"])
    from geo_zonal.research import Rows
    from geo_zonal.report import write_report,capture
    from geo_zonal.variables import matches
    from geo_zonal.formulas import Formula,Definition,bind,Adjustment,provenance
    from geo_zonal.spatial import analyze
    from geo_zonal.contacts import contacts,contrast_layer
    from geo_zonal.research import paired_rows,make_layer
    from geo_zonal.widgets import CHECK,ROLE
    from geo_zonal.guide import BRIEF,METHODS,NAMES
    print('QGIS',Qgis.QGIS_VERSION,flush=True)
    test_docking()
    assert len(BRIEF)==len(METHODS)==len(NAMES)==16
    for bad in ['A[0]','A.x','open(A)','(A>3)','A and B','(lambda:1)()','A + 1j','1']:
        try:
            Formula(bad)
        except ValueError:
            continue
        raise AssertionError(bad)
    res=Formula("A/B",.01).compute(dict(A=[10,1,1,1,1,np.nan],B=[2,0,.005,-.009,2,3]))
    np.testing.assert_allclose(res,[5,np.nan,np.nan,np.nan,.5,np.nan])
    assert np.isnan(Formula("sqrt(A)").compute(dict(A=-2)))
    for mode,correct in enumerate([[-.2,.5,2],[.01,.71,2.21],[.01,.5,2],[np.nan,.5,2],[-.19,.51,2.01]]):
        adj=Adjustment(mode,.01,"A",{"A":-.2})
        np.testing.assert_allclose(adj.apply("A",np.array([-.2,.5,2.])),correct)
        assert adj.apply("B",-.2)==-.2
    assert Adjustment(1,.01,"A",{"A":.2}).apply("A",.2)==.2
    assert matches("Landsat 8/9","LC08_L2SP_X_SR_B5","Banda 1",True)
    assert matches("Sentinel-2","S2B_MSIL2A_001","Banda 1: B8A",False)
    assert matches("ASTER","ASTER_03N","B3N",False)
    assert not matches("Sentinel-2","Random","B4",False)
    assert not matches("Landsat 8/9","LC09_stack","Banda 1",False)
    rng=np.random.default_rng(1234)
    data=rng.normal(size=(700,3))
    for k,v in [(1,data),(2,np.vstack((data-4,data+4)))]:
        g=drain(compare_gmm(v,4))
        print('Esperado',k,'GMM',g['k'],'silhueta',g['sil'],flush=True)
        assert g['k']==k
        np.testing.assert_allclose(g['probs'].sum(1),1)
    scores,ratio,weight=pca(data)
    np.testing.assert_allclose(scores@weight.T,(data-data.mean(0))/data.std(0),atol=1e-12)
    assert np.isclose(sum(ratio),100)
    score,_=drain(silhouette(np.array([[0],[1],[5],[6]],float),np.array([1,1,2,2])))
    assert np.isclose(score,1-(1/5.5+1/4.5)/2)
    for dim in [1,2]:
        _,pdf,_,e=density(data[:,:dim],1)
        assert abs(pdf.sum()*np.prod([x[1]-x[0] for x in e])-1)<.001
    x=np.array([1.,2.,3.])
    assert separation(x,x)==[.5,_t("Tie"),0.,100.,0.]
    assert separation(x,x+3)==[1.,"B",-3.,0.,"∞"]
    assert np.isclose(separation(x,x+1)[0],7/9)
    assert separation(x[:0],x)==[None]*5
    assert separation(np.ones(8),np.ones(9))[2] is None
    assert agreement([0,0,1,1],[1,1,0,0])==[0,0,1.]
    np.testing.assert_allclose(agreement([0,0,1,1],[0,1,0,1]),[50,2,-.5])
    labels=np.repeat([1,2],5)
    xy=np.array([[v*10+j,0] for v in [0,1] for j in range(5)])
    obs,exp=neighbors(xy,labels)
    assert obs==100 and np.isclose(exp,400/9)
    for method in ("Pearson","Spearman","Kendall"):
        detail=dict(title="Matriz",labels=["K","eU","Constante"])
        vals=np.array([[1,4,1],[1,4,1],[2,2,1],[3,0,1]],float)
        drain(correlation(detail,Rows("A",None,vals[:,:2],None,vals,False),method))
        assert np.isclose(detail["cor"][0,1],-1) and detail["rows"][2][3] is None
    print("Estatística e expressões OK",flush=True)
    project=QgsProject.instance()
    crs=QgsCoordinateReferenceSystem("EPSG:31983")
    project.setCrs(crs)
    poly=QgsVectorLayer("Polygon?crs=EPSG:31983&field=unidade:string","Unidades","memory")
    pts=QgsVectorLayer("Point?crs=EPSG:31983&field=K:double&field=eTh:double&field=eU:double&field=outro:double","Pontos","memory")
    ox,oy=350000,7430000
    for n,name in enumerate(["Granito","Vizinha","Outra"]):
        x=ox+n*1000
        f=QgsFeature(poly.fields())
        f.setGeometry(QgsGeometry.fromPolygonXY([[QgsPointXY(x+i,oy+j) for i,j in [(0,0),(1000,0),(1000,1000),(0,1000),(0,0)]]]))
        f.setAttributes([name])
        assert poly.dataProvider().addFeatures([f])[0]
    batch=[]
    for x in range(25,3000,50):
        for y in range(25,1000,50):
            f=QgsFeature(pts.fields())
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x+ox,y+oy)))
            base=3 if y<500 else 6
            f.setAttributes([base+rng.normal()*.2,0 if x==25 else base*3+rng.normal(),base+rng.normal()*.4,10 if x<1000 else 4])
            batch.append(f)
    assert pts.dataProvider().addFeatures(batch)[0]
    project.addMapLayers([poly,pts])
    class TestInterface:
        w=QMainWindow()
        c=QgsMapCanvas()
        def mainWindow(self):return self.w
        def activeLayer(self):return poly
        def mapCanvas(self):return self.c
    iface=TestInterface()
    iface.c.setDestinationCrs(crs)
    from geo_zonal import classFactory
    assert classFactory(iface).iface==iface
    panel=Panel(iface)
    def failed(e):raise e
    panel.error=failed
    def run(job,done):
        done(drain(job))
    panel.start=run
    panel.mode.setCurrentIndex(1)
    panel.quick(_t("Gamma-ray spectrometry"))
    assert sum(it.checkState(0)==CHECK for it in panel.leaves)==3
    refs={letter:(pts.id(),key,False) for letter,key in zip("AB",["eU","eTh"])}
    from qgis.PyQt.QtWidgets import QApplication,QDialog
    def exercise_calculator():
        dlg=QApplication.activeModalWidget()
        assert dlg and isinstance(dlg,QDialog)
        combos=dlg.findChildren(QComboBox)
        template=next(c for c in combos if c.findText("eU / eTh")>=0)
        template.setCurrentIndex(template.findText("eU / eTh"))
        operands=[c for c in combos if c.findText("Pontos · eU")>=0]
        for cb,name in zip(operands,("eU","eTh")):
            cb.setCurrentIndex(cb.findText("Pontos · "+name))
        adjust=next(c for c in combos if c.findText(_t("No adjustment"))>=0)
        assert adjust.currentIndex()==0
        adjust.setCurrentIndex(1)
        QApplication.processEvents()
        if os.environ.get("GEO_CHECK"):
            dlg.grab().save(str(Path(os.environ["GEO_CHECK"])/"calculator.png"))
        adjust.setCurrentIndex(0)
        next(b for b in dlg.findChildren(QPushButton) if b.text()==_t("Apply")).click()
    QTimer.singleShot(10,exercise_calculator)
    panel.calculator()
    assert panel.definitions["U_Th"].refs==refs
    panel.refresh()
    if os.environ.get("GEO_CHECK"):
        iface.w.show()
        panel.setFloating(True)
        panel.resize(1000,600)
        panel.show()
        QApplication.processEvents()
        panel.grab().save(str(Path(os.environ["GEO_CHECK"])/"data.png"))
    panel.calculate()
    assert len(panel.results)==4 and panel.results["U_Th"][0].stats["N"]==380
    trans=bind(Definition("Razão ajustada",Formula("A/B"),refs,"",1,.01,"B"),project)
    shifted,_=drain(analyze(poly,False,"unidade",True,[trans]))
    assert shifted[trans.name][0].stats["N"]==400
    assert trans.calc[3].minima=={"B":0.}
    assert "0.01" in provenance(trans)
    first=next(pts.getFeatures())
    val=shifted[trans.name][0]
    assert np.isclose(val.v[val.ids==first.id()][0],first['eU']/.01)
    val=shifted[trans.name][2]
    ref=pts.getFeature(int(val.ids[0]))
    assert np.isclose(val.v[0],ref["eU"]/(ref["eTh"]+.01))
    print("Translação por camada em pontos OK")
    print('Cálculo via painel',list(panel.results),flush=True)
    from geo_zonal.export import save
    from openpyxl import load_workbook
    bookpath=out/"result.xlsx"
    drain(save(str(bookpath),"xlsx",panel.results,panel.description,panel.style_spec,0))
    book=load_workbook(bookpath)
    assert book[_t("Summary")].max_row==13 and "U_Th" in book[_t("Method")]["B2"].value
    plots=book[_t("Plot data")]
    linked=[cell.value for row in plots.iter_rows() for cell in row if cell.data_type=="f"]
    assert linked and all(_t("Boxes") in formula for formula in linked)
    book.close()
    csvpath=out/"summary.csv"
    drain(save(str(csvpath),"summary",panel.results,panel.description))
    assert "U_Th" in csvpath.read_text(encoding="utf-8-sig")
    panel.tabs.setCurrentIndex(3)
    snapshots={}
    for i in range(len(NAMES)):
        panel.ana.setCurrentIndex(i)
        panel.explain()
        assert panel.guide_dialog is not None
        from qgis.PyQt.QtWidgets import QTextBrowser,QTabWidget
        guide=panel.guide_dialog.findChild(QTabWidget)
        assert [guide.tabText(i) for i in range(guide.count())]==[_t("How to interpret"),_t("Calculation details")]
        overview=guide.widget(0).findChild(QTextBrowser).toPlainText()
        assert all(term not in overview.lower() for term in ("granite","geophys","facies","geolog"))
        assert all(term not in overview.lower() for term in ("granito","geofís","fácies","geológ","euth"))
        if i==13:
            assert NAMES[i]==_t("Correlation matrix")
            assert all(m in overview for m in ("Pearson","Spearman","Kendall"))
        assert len(overview.split())>=45 and (("Example" if ENGLISH else "Exemplo") in overview or i in (6,13))
        if os.environ.get("GEO_CHECK"):
            QApplication.processEvents()
            panel.guide_dialog.grab().save(str(Path(os.environ["GEO_CHECK"])/f"guide_{i}.png"))
        panel.guide_dialog.close()
        if i in (5,7,8,10,13,14,15):
            panel.analysis_keys["cluster"]=list(panel.results)[:3]
            panel.keys_note()
        if i==6:
            panel.length.setValue(250)
            panel.neighbor.setCurrentIndex(panel.neighbor.findText("Vizinha"))
        if i in (8,10):
            panel.a_count.setValue(4)
        panel.run_analysis()
        result=panel.analysis_result
        print(i,result["info"],flush=True)
        panel.a_plot.save(str(out/f"plot_{i}.png"))
        def capture(name):
            if os.environ.get("GEO_CHECK"):
                QApplication.processEvents()
                panel.a_plot.redraw()
                panel.grab().save(str(Path(os.environ["GEO_CHECK"])/(name+".png")))
        capture(f"analysis_{i}")
        if i==8:
            assert result["display"]==2
            assert sum(row[1] for row in result["rows"])==400
        if i in (8,13,15):
            snapshots[NAMES[i]]=panel.session_record()
        if i==11:
            np.testing.assert_allclose(result["z"].mean(0),0,atol=1e-11)
        if i==12:
            assert panel.ana_options.indexOf(panel.a_zone)>=0 and panel.ana_options.indexOf(panel.other_zone)>=0
            assert panel.ana_header.indexOf(panel.edit_keys)>=0
            if os.environ.get("GEO_CHECK"):
                for combo,txt in zip([panel.a_zone,panel.other_zone],["Setor central da região norte · FID 4","Setor central da região leste · FID 27"]):
                    combo.setItemText(combo.currentIndex(),txt)
                    assert combo.toolTip()==txt
                for w in (1000,760):
                    panel.resize(w,490)
                    capture(f"comparison_{w}")
                    assert panel.a_zone.y()==panel.other_zone.y()
                    assert abs(panel.a_zone.width()-panel.other_zone.width())<=1
                panel.resize(1000,600)
            assert all(.5<=row[1]<=1 for row in result["rows"])
        if i==13:
            assert panel.ana_header.indexOf(panel.a_zone)>=0 and panel.ana_options.indexOf(panel.edit_keys)>=0
            assert panel.other_zone.isHidden()
            assert ("straight-line" if ENGLISH else "reta") in panel.a_brief.text()
            for m in ("Kendall","Spearman"):
                panel.corr_type.setCurrentText(m)
                assert (("two locations" if ENGLISH else "dois locais") if m=="Kendall" else ("ranks" if ENGLISH else "ordem")) in panel.a_brief.text()
                panel.run_analysis()
                assert panel.analysis_result["title"].endswith(m)
            snapshots[NAMES[i]]=panel.session_record()
        if i==14:
            assert all(0<=r[1]<=100 for r in result["rows"])
        if i==15:
            assert len(result["rows"])==3
            assert np.isclose(np.mean([r[1] for r in result["rows"]]),1)
            assert all(r[5] in (1,2) for r in result["rows"])
            panel.a_table.cellDoubleClicked.emit(1,0)
            assert panel.ana.currentIndex()==8 and panel.a_zone.currentText()==result["rows"][1][0]
            assert panel.a_count.value()==2 and len(panel.analysis_keys["cluster"])==3
        if i==6:
            assert len(result["segments"])==4 and result["nread"]==400
            for j in (1,2,0):
                panel.presentation.setCurrentIndex(j)
                capture(f"contact_{j}")
                panel.a_plot.save(str(out/f"contact_{j}.png"))
            panel.segment.setCurrentIndex(2)
            snapshots["Contato"]=panel.session_record()
            panel.analysis_layer()
            layer=next(l for l in project.mapLayers().values() if l.name().startswith(("Contrast ·" if ENGLISH else "Contraste ·")))
            assert layer.featureCount()==4
            print("Cores", [cat.symbol().color().name() for cat in layer.renderer().categories()])
            from geo_zonal.contacts import COLORS
            assert [cat.symbol().color().name() for cat in layer.renderer().categories()]==COLORS
        if i==7:
            panel.select_range((-2,2,-2,2,True))
            panel.drop_selection()
            panel.analysis_layer()
        if i==8:
            block=result["series"][0]
            group=block.classes
            zero=block.values[:,1]==0
            print('eTh zero, por classe',[(j,int(((group==j)&zero).sum()),int((group==j).sum())) for j in sorted(set(group))])
            assert set(group[zero]).isdisjoint(set(group[~zero]))
            clean=drain(compare_gmm(block.values[~zero],4))
            assert clean["k"]==2
            print("GMM sem faixa nula",clean["k"])
            panel.presentation.setCurrentIndex(1)
            capture("gmm_groups")
            panel.analysis_layer()
            layer=next(l for l in project.mapLayers().values() if l.name().startswith(_t("GMM groups")))
            assert layer.featureCount()==400 and layer.fields().indexFromName('p_2')>0
        if i==9:
            panel.a_y.setCurrentIndex(2)
            panel.run_analysis()
            assert panel.analysis_result['pdf'].ndim==2
            panel.a_plot.save(str(out/"kde2.svg"))
    print("Análises e gráficos QGIS OK",flush=True)
    panel.tabs.setCurrentIndex(1)
    panel.select(2)
    panel.review(2)
    snapshots["<script>"]=panel.session_record()
    panel.undo_review()
    panel.tabs.setCurrentIndex(2)
    panel.minimum.setValue(13)
    panel.rule_table.item(0,3).setText("0,025")
    snapshots["Busca"]=panel.session_record()
    panel.tabs.setCurrentIndex(0)
    snapshots["Dados"]=panel.session_record()
    panel.store_sessions(snapshots)
    saved=panel.read_sessions()
    assert len(saved)==len(snapshots) and project.isDirty()
    path=out/"relatorio.html"
    write_report(path,[(k,v["report"]) for k,v in saved.items() if "report" in v])
    html=path.read_text("utf8")
    assert ('lang="en"' if ENGLISH else 'lang="pt-BR"') in html
    assert "MAPSTATS" in html and "GeoZonal" not in html
    assert "<script>" not in html and "&lt;script&gt;" in html and html.count("data:image/png;base64,")==5
    assert "U_Th = A / B" in html and "Spearman" in html
    panel.definitions.clear()
    panel.mark()
    panel.restore_record(saved["Dados"])
    assert panel.definitions["U_Th"].refs==refs
    panel.minimum.setValue(1)
    panel.restore_record(saved["Busca"])
    assert panel.minimum.value()==13 and panel.rule_table.item(0,3).text()=="0,025"
    panel.restore_record(saved["<script>"])
    assert panel.current.excluded==1 and panel.history
    panel.restore_record(saved["Contato"])
    assert panel.analysis_result["selected_segment"]==2 and panel.neighbor.currentText()=="Vizinha"
    panel.restore_record(saved[NAMES[13]])
    assert panel.corr_type.currentText()=="Spearman" and len(panel.analysis_result["rows"])==3
    panel.restore_record(saved[NAMES[8]])
    assert panel.analysis_result["display"]==2 and panel.a_count.value()==4
    print("Configurações, revisão, análises e HTML OK",flush=True)
    other=bind(Definition("Contraste",Formula("A"),{"A":(pts.id(),"outro",False)}),project)
    res,shapes=drain(analyze(poly,False,"unidade",True,[other]))
    sa,sb=res["Contraste"][0],res["Contraste"][2]
    c=drain(contacts(sa,shapes["Granito"],crs,100,3,300,5,shapes["Vizinha"],sb))
    assert [r[8] for r in c['summary']]==[6,6,6,6]
    assert c['nread']==240 and c["dist"][-1]==1000 and len(c["segments"])==4
    c=drain(contacts(sa,shapes["Granito"],crs,100,3,300,50,shapes["Vizinha"],sb))
    assert all(r[8] is None for r in c['summary'])
    try:
        drain(contacts(sa,shapes["Granito"],crs,100,3,300,5,shapes["Outra"]))
    except ValueError:
        pass
    else:
        raise AssertionError("Contato inexistente")
    c=drain(contacts(sa,shapes["Granito"],crs,100,3))
    assert len(c["segments"])==1 and len(c["profile"])==6
    def raster(name,arr,step):
        path=str(out/(name+".tif"))
        ds=gdal.GetDriverByName("GTiff").Create(path,arr.shape[1],arr.shape[0],1,gdal.GDT_Float64)
        ds.SetGeoTransform([ox,step,0,oy+1000,0,-step])
        ds.SetProjection(crs.toWkt())
        band=ds.GetRasterBand(1)
        band.SetNoDataValue(-9999)
        band.WriteArray(arr)
        band=None
        ds=None
        layer=QgsRasterLayer(path,name)
        assert layer.isValid()
        project.addMapLayer(layer)
        return layer
    a=np.full((20,60),8.,float)
    a[0,0]=-9999
    a[:,20:]=2
    b=np.full((40,120),2.,float)
    b[2:4,:2]=0
    l1,l2=raster("eU",a,50),raster("eTh",b,25)
    ch=bind(Definition("U_Th",Formula("A/B"),{"A":(l1.id(),1,True),"B":(l2.id(),1,True)}),project)
    res,_=drain(analyze(poly,False,"unidade",True,[ch]))
    sa,sb=res["U_Th"][0],res["U_Th"][2]
    assert sa.stats["N"]==398 and sa.stats["Median"]==4 and sb.stats["Median"]==1,sa.stats
    c=drain(contacts(sa,shapes["Granito"],crs,100,3,250,5,shapes["Vizinha"],sb))
    assert [r[8] for r in c['summary']]==[3]*4
    shift=bind(Definition("Translação",Formula("A/B"),{"A":(l1.id(),1,True),"B":(l2.id(),1,True)},"",1,.01),project)
    shifted,_=drain(analyze(poly,False,"unidade",True,[shift]))
    assert shift.calc[3].minima=={"A":2.,"B":0.}
    assert shifted["Translação"][0].stats["N"]==399
    assert np.isclose(shifted["Translação"][0].stats["Maximum"],800.)
    print("Translação por banda raster OK")
    from geo_zonal.stats import Channel
    from geo_zonal.spatial import Grid
    channels=[Channel(layer,1,layer.name(),True,crs,grid=Grid.read(layer)) for layer in (l1,l2)]
    computed,sh=drain(analyze(poly,False,"unidade",True,channels))
    from geo_zonal.diagnostics import heterogeneity,discrimination
    h=dict(labels=["eU","eTh"])
    groups=list(zip(*computed.values()))
    drain(heterogeneity(h,groups,sh,crs))
    assert len(h["rows"])==3 and h["rows"][0][2] in (399,400)
    d=dict(title="Teste",ref="Granito",labels=h["labels"])
    drain(discrimination(d,groups,0,2))
    assert d["rows"][0][1]==1. and d["rows"][0][2]=="A" and d["rows"][0][4]==0.
    print("Triagem em rasters e AUC conhecida OK")
    from geo_zonal import point_search,raster_search
    cfg=dict(report=shapes,kind=0,cut=None,view=None,omit=False,minimum=1,percentile=95,line=None,link=65,
             weight=0,resampling=0,pixel=0,base=None,surface=False,context="teste",minlines=1)
    report=drain(point_search.run([panel.results["U_Th"][0]],[(0,20)],"Granito",shapes["Granito"],crs,cfg))
    assert report[1][0][1:3]==[380,380]
    print("Busca com razão em pontos",report[1][0])
    report=drain(raster_search.run([sa],[(3,5)],"Granito",shapes["Granito"],crs,cfg))
    assert report[1][0][1:3]==[398,398] and report[1][1][2]==0
    print("Busca com razão em raster",report[1][0])
    print('Raster, pontos e contatos OK',flush=True)
    panel.clear_analysis()
    project.cleared.disconnect(panel.reset_project)
    panel.deleteLater()
    iface.c.deleteLater()
    project.clear()

if __name__=="__main__":
    gdal.UseExceptions()
    QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"],True)
    app=QgsApplication([],False,str(out/"profile"))
    app.initQgis()
    if os.environ.get("GEO_CHECK"):
        from qgis.PyQt.QtGui import QFont,QFontDatabase
        for font in ("segoeui","segoeuib"):
            QFontDatabase.addApplicationFont("C:/Windows/Fonts/"+font+".ttf")
        app.setFont(QFont("Segoe UI",9))
    try:
        test()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
    print("TODOS OS TESTES PASSARAM",flush=True)
    app.exitQgis()
