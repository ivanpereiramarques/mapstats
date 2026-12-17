"""Reopen a synthetic project, restore all seven recipes and never write to disk."""
import os, sys, hashlib, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"]="offscreen"
from example import example_panel, release_panel, QgsApplication, QgsProject
from geo_zonal.i18n import LANGUAGE, ENGLISH
from geo_zonal.report import render
from osgeo import gdal

def verify(path):
    before=hashlib.sha256(path.read_bytes()).digest()
    p=QgsProject.instance()
    assert p.read(str(path.resolve())),p.error()
    layers=sorted(p.mapLayers().values(),key=lambda l:l.featureCount())
    assert [l.featureCount() for l in layers]==[3,3000]
    panel=example_panel(layers[0])
    entries=panel.read_sessions()
    assert len(entries)==7
    for key,record in entries.items():
        panel.restore_record(record)
        data=panel.analysis_result
        assert data and data["mode"]==record["analysis"]["mode"]
        if data["mode"]==8:
            assert data["gmm"]["k"]==2 and sorted(row[1] for row in data["rows"])==[451,466]
        if data["mode"]==6:
            assert len(data["segments"])==23 and panel.neighbor.currentIndex()==0
        print(key,data["title"],flush=True)
    new=panel.session_record()
    html=render([("Test",new["report"])])
    assert ("Cross section" in html or "Heatmap" in html) if ENGLISH else ("Perfil transversal" in html or "Mapa de calor" in html)
    release_panel(panel)
    p.clear()
    assert hashlib.sha256(path.read_bytes()).digest()==before
    print("PROJECT OK",path.name,LANGUAGE,flush=True)

if __name__=="__main__":
    gdal.UseExceptions()
    with tempfile.TemporaryDirectory() as temp:
        QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"],True)
        app=QgsApplication([],False,temp)
        app.initQgis()
        for arg in sys.argv[1:]:
            verify(Path(arg))
        app.exitQgis()
