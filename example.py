"""Gera o exemplo portátil com dados inteiramente sintéticos."""
import os,sys,tempfile,zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"]="offscreen"
if __name__=="__main__":
    os.environ["MAPSTATS_LANGUAGE"]="en"
os.environ["OPENBLAS_NUM_THREADS"]="1"
from qgis.core import (QgsApplication,QgsProject,QgsCoordinateReferenceSystem,QgsVectorLayer,
    QgsCategorizedSymbolRenderer,QgsRendererCategory,QgsMarkerSymbol,QgsFillSymbol,QgsReferencedRectangle,
    QgsRectangle)
from osgeo import gdal,ogr,osr
import numpy as np
from test_geozonal import drain
from geo_zonal.stats import Channel
from geo_zonal.spatial import analyze
from geo_zonal.research import paired_rows
from geo_zonal.populations import compare_gmm
from geo_zonal.contacts import contacts

def example_panel(units):
    from qgis.PyQt.QtWidgets import QMainWindow
    from qgis.gui import QgsMapCanvas
    from geo_zonal.plugin import Panel
    class Interface:
        def __init__(self):
            self.win=QMainWindow()
            self.canvas=QgsMapCanvas()
        def activeLayer(self):
            return units
        def mainWindow(self):
            return self.win
        def mapCanvas(self):
            return self.canvas
    panel=Panel(Interface())
    panel.start=lambda job,done:done(drain(job))
    def fail(exc):
        raise exc
    panel.error=fail
    return panel

def release_panel(panel):
    panel.clear_analysis()
    panel.project.cleared.disconnect(panel.reset_project)
    panel.iface.canvas.deleteLater()
    panel.iface.win.deleteLater()
    panel.deleteLater()

def add_examples(units,points,directory):
    from geo_zonal.formulas import Formula,Definition
    from geo_zonal.report import write_report
    from geo_zonal.widgets import ROLE,CHECK,OFF
    panel=example_panel(units)
    panel.mode.setCurrentIndex(1)
    panel.field.setCurrentText("unit")
    refs={"A":(points.id(),"eU",False),"B":(points.id(),"eTh",False)}
    panel.definitions["U_Th"]=Definition("U_Th",Formula("A/B"),refs)
    panel.refresh()
    for item in panel.leaves:
        field=item.data(0,ROLE)[1]
        item.setCheckState(0,CHECK if field in ("K","eTh","eU","U_Th","Edge") else OFF)
        item.setText(2,{"K":"%","eTh":"ppm","eU":"ppm"}.get(field,""))
    panel.calculate()
    panel.area.setCurrentText("Granite")
    panel.tabs.setCurrentIndex(3)
    keys=[key for key,v in panel.results.items() if v[0].channel.key in ("K","eTh","eU")]
    assert len(keys)==3
    records={}
    for number,(mode,title) in enumerate([(15,"Which unit should I investigate?"),(8,"Two groups in granite"),
            (13,"K, eTh and eU in granite"),(14,"Removing one channel at a time"),
            (11,"Profiles of three units"),(12,"Granite and gneiss"),(6,"Segments of the granite boundary")],1):
        panel.ana.setCurrentIndex(mode)
        panel.a_zone.setCurrentText("Granite")
        panel.analysis_keys[panel.group_key()]=keys.copy()
        panel.keys_note()
        if mode==13:
            panel.corr_type.setCurrentText("Spearman")
        if mode==12:
            panel.other_zone.setCurrentText("Gneiss")
        if mode==6:
            panel.length.setValue(500)
            key=next(key for key,v in panel.results.items() if v[0].channel.key=="Edge")
            panel.a_x.setCurrentIndex(panel.a_x.findData(key))
        panel.run_analysis()
        if mode==6:
            panel.presentation.setCurrentIndex(1)
        if mode==8:
            assert panel.analysis_result["gmm"]["k"]==2
        if mode==15:
            print("Triagem",panel.analysis_result["rows"],flush=True)
            assert panel.analysis_result["rows"][0][0]=="Granite"
        print(panel.analysis_result["title"],panel.analysis_result["info"],flush=True)
        records[f"{number:02d} · {title}"]=panel.session_record()
    panel.store_sessions(records)
    write_report(str(Path(directory)/"MapStats_Report_0.6.1.html"),[(name,state["report"]) for name,state in records.items()])
    release_panel(panel)

def create(directory):
    Path(directory).mkdir(parents=True,exist_ok=True)
    p=QgsProject.instance()
    crs=QgsCoordinateReferenceSystem("EPSG:31983")
    p.setCrs(crs)
    p.setTitle("MapStats · Intrusion and boundary | synthetic data")
    x0,y0=400000.,7480000.
    rng=np.random.default_rng(818)
    # Vértices comuns às duas encaixantes e ao granito.
    def ring(t):
        radius=1850*(1+.085*np.sin(3*t)-.05*np.cos(5*t))
        return np.array([radius*np.cos(t),radius*np.sin(t)*.85])
    theta=np.linspace(0,2*np.pi,161)
    rim=ring(theta).T.round(3)
    rim[-1]=rim[0]
    rim[0,1]=rim[80,1]=0
    def polygon(points):
        r=ogr.Geometry(ogr.wkbLinearRing)
        for x,y in points:
            r.AddPoint_2D(x+x0,y+y0)
        r.CloseRings()
        g=ogr.Geometry(ogr.wkbPolygon)
        g.AddGeometry(r)
        assert g.IsValid()
        return g
    shapes=[polygon(rim),polygon([*rim[:81],(-3000,0),(-3000,2500),(3000,2500),(3000,0)]),
            polygon([*rim[80:],(3000,0),(3000,-2500),(-3000,-2500),(-3000,0)])]
    names=["Granite","Gneiss","Quartzite"]
    sr=osr.SpatialReference()
    sr.ImportFromEPSG(31983)
    def create_layer(key,kind,fields):
        path=p.createAttachedFile(key+".gpkg")
        os.unlink(path)
        ds=ogr.GetDriverByName("GPKG").CreateDataSource(path)
        layer=ds.CreateLayer(key,sr,kind)
        for name in fields:
            layer.CreateField(ogr.FieldDefn(name,ogr.OFTString if name=="unit" else ogr.OFTReal))
        layer.StartTransaction()
        return path,ds,layer
    def add(layer,geometry,props):
        f=ogr.Feature(layer.GetLayerDefn())
        f.SetGeometry(geometry)
        for j,v in enumerate(props):
            f.SetField(j,v)
        assert layer.CreateFeature(f)==0
    path,ds,layer=create_layer("units",ogr.wkbPolygon,["unit"])
    for name,g in zip(names,shapes):
        add(layer,g,[name])
    layer.CommitTransaction()
    layer=ds=None
    units=QgsVectorLayer(path,"Synthetic units","ogr")
    assert units.isValid()
    cats=[]
    for name,color in zip(names,["#f5d5c6","#d6e7e3","#efe8c6"]):
        sym=QgsFillSymbol.createSimple({"color":color,"outline_color":"#4b6268","outline_width":"0.42"})
        cats.append(QgsRendererCategory(name,sym,name))
    units.setRenderer(QgsCategorizedSymbolRenderer("unit",cats))
    p.addMapLayer(units)
    path,ds,layer=create_layer("readings",ogr.wkbPoint,["K","eTh","eU","Edge"])
    for dx in np.arange(-2950.,3000,100.):
        for dy in np.arange(-2450.,2500,100.):
            g=ogr.Geometry(ogr.wkbPoint)
            g.AddPoint_2D(x0+dx,y0+dy)
            idx=next(j for j,shape in enumerate(shapes) if shape.Intersects(g))
            if idx==0:
                centers=[3.2,13,2.2] if dx<.25*dy else [4.5,24,4.8]
            else:
                centers=[2.1,9,1.3] if idx==1 else [.8,3,.7]
            k,th,u=rng.normal(centers,[.19,1.,.19])
            distance=g.Distance(shapes[0].GetGeometryRef(0))
            signal=2+8*np.exp(-distance/155.)*(1 if dx>=0 else .12)+rng.normal(0,.14)
            add(layer,g,[round(float(a),4) for a in (k,th,u,signal)])
    layer.CommitTransaction()
    layer=ds=None
    points=QgsVectorLayer(path,"Synthetic readings · 100 m grid","ogr")
    assert points.isValid()
    points.renderer().setSymbol(QgsMarkerSymbol.createSimple(dict(name="circle",color="#537380",outline_style="no",size="0.54")))
    p.addMapLayer(points)
    p.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(QgsRectangle(x0-3200,y0-2700,x0+3200,y0+2700),crs))
    filename=str(Path(directory).absolute()/"MapStats_Example_0.6.1.qgz")
    add_examples(units,points,directory)
    assert p.write(filename),p.error()
    units=points=None
    p.clear()
    import re
    with zipfile.ZipFile(filename) as z:
        entries=[(key,z.read(key)) for key in z.namelist()]
    with zipfile.ZipFile(filename,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for key,content in entries:
            if key.endswith(".qgs"):
                content=re.sub(rb' saveUser(Full)?="[^"]*"|<author>[^<]*</author>',b'',content)
            z.writestr(key,content)
    print(zipfile.ZipFile(filename).namelist())
    assert p.read(filename),p.error()
    layers=list(p.mapLayers().values())
    print([(a.name(),a.featureCount(),a.isValid()) for a in layers])
    assert len(layers)==2 and all(l.isValid() for l in layers)
    units,points=sorted(layers,key=lambda l:l.featureCount())
    assert points.featureCount()==3000 and units.featureCount()==3
    panel=example_panel(units)
    records=panel.read_sessions()
    assert len(records)==7
    panel.restore_record(records["02 · Two groups in granite"])
    assert panel.analysis_result["gmm"]["k"]==2 and "U_Th" in panel.results
    assert sorted(int(v[1]) for v in panel.analysis_result["rows"])==[451,466]
    print("Projeto reaberto e análise restaurada",flush=True)
    release_panel(panel)
    channels=[Channel(points,key,key,False,crs) for key in ["K","eTh","eU","Edge"]]
    results,shapes=drain(analyze(units,False,"unit",True,channels))
    ix=list(shapes).index("Granite")
    block=drain(paired_rows([results[key][ix] for key in ["K","eTh","eU"]],shapes["Granite"],crs,False))
    g=drain(compare_gmm(block.values,5))
    print('Granite',len(block),'BIC escolheu',g["k"],'classes',np.bincount(g['classes']),flush=True)
    assert g["k"]==2
    for name in ("Gneiss","Quartzite",None):
        other=None if not name else results["Edge"][list(shapes).index(name)]
        d=drain(contacts(results["Edge"][ix],shapes["Granite"],crs,100,5,500,1,shapes.get(name),other))
        print('Contato',name,len(d['segments']),d['nread'])
        assert len(d["segments"])>=9 and d["nread"]>400
    p.clear()

if __name__=="__main__":
    gdal.UseExceptions()
    with tempfile.TemporaryDirectory() as temp:
        QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"],True)
        app=QgsApplication([],False,temp)
        app.initQgis()
        create(sys.argv[1] if len(sys.argv)>1 else ".")
        app.exitQgis()
