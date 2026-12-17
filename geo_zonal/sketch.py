"""Measure a temporary area without editing the active layer."""
from .i18n import translate as _t
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.core import QgsGeometry,QgsPointXY,QgsWkbTypes,QgsFeature,QgsVectorLayer
from qgis.gui import QgsMapTool,QgsRubberBand

QUICK="__geozonal_sketch__"

def band(canvas):
    item=QgsRubberBand(canvas,QgsWkbTypes.PolygonGeometry)
    item.setFillColor(QColor(255,172,21,28))
    item.setStrokeColor(QColor("#e6860d"))
    item.setWidth(2)
    return item

class Sketch(QgsMapTool):
    def __init__(self,panel):
        canvas=panel.iface.mapCanvas()
        super().__init__(canvas)
        self.owner=panel
        self.points=[]
        self.preview=None
        self.old=None
        self.setCursor(Qt.CursorShape.CrossCursor)

    def begin(self):
        if self.canvas().mapTool()!=self:
            self.old=self.canvas().mapTool()
            self.canvas().setMapTool(self)
        self.crs=self.canvas().mapSettings().destinationCrs()
        self.points=[]
        if self.preview is None:
            self.preview=band(self.canvas())
        self.preview.reset(QgsWkbTypes.PolygonGeometry)
        self.owner.status(_t("Click to add vertices. Right-click to finish and calculate. Backspace undoes a vertex. Esc cancels."))

    def deactivate(self):
        if self.preview is not None:
            self.canvas().scene().removeItem(self.preview)
            self.preview=None
        self.points=[]
        super().deactivate()

    def stop(self):
        if self.canvas().mapTool()==self:
            old=self.old
            self.old=None
            if old is not None:
                try:
                    self.canvas().setMapTool(old)
                    return
                except RuntimeError:
                    pass
            self.canvas().unsetMapTool(self)

    def paint(self,extra=None):
        self.preview.reset(QgsWkbTypes.PolygonGeometry)
        pts=self.points+([extra] if extra is not None else [])
        for i,p in enumerate(pts):
            self.preview.addPoint(p,i==len(pts)-1)

    def canvasMoveEvent(self,event):
        if self.points:
            self.paint(self.toMapCoordinates(event.pos()))

    def canvasReleaseEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton:
            p=self.toMapCoordinates(event.pos())
            if not self.points or self.points[-1]!=p:
                self.points.append(QgsPointXY(p))
            self.paint()
        elif event.button()==Qt.MouseButton.RightButton:
            self.complete()

    def keyPressEvent(self,event):
        key=event.key()
        if key==Qt.Key.Key_Escape:
            self.stop()
            self.owner.status(_t("Sketch canceled."))
        elif key in (Qt.Key.Key_Backspace,Qt.Key.Key_Delete):
            if self.points:
                self.points.pop()
            self.paint()
        elif key in (Qt.Key.Key_Return,Qt.Key.Key_Enter):
            self.complete()
        else:
            super().keyPressEvent(event)

    def complete(self):
        if self.crs!=self.canvas().mapSettings().destinationCrs():
            self.stop()
            self.owner.status(_t("The map CRS changed. Draw the area again."))
            return
        if len(self.points)<3:
            self.owner.status(_t("Add at least three vertices or press Esc."))
            return
        pts=self.points[:]
        if pts[0]!=pts[-1]:
            pts.append(pts[0])
        g=QgsGeometry.fromPolygonXY([pts])
        if g.isEmpty() or not g.isGeosValid() or g.area()<=0:
            self.owner.status(_t("Invalid outline. Use Backspace to remove the last vertex."))
            return
        self.stop()
        self.owner.apply_sketch(g,self.crs)

class SketchPanel:
    def init_sketch(self):
        self.draft=None
        self.outline=None
        self.sketch=Sketch(self)

    def zone_layer(self):
        key=self.poly.currentData()
        return self.draft if key==QUICK else self.project.mapLayer(key or "")

    def begin_sketch(self):
        if self.sketch.canvas().mapTool()==self.sketch:
            self.sketch.stop()
            self.status(_t("Sketch canceled."))
            return
        if not self.iface.mapCanvas().mapSettings().destinationCrs().isValid():
            self.status(_t("Set the map CRS before drawing."))
            return
        self.sketch.begin()

    def apply_sketch(self,g,crs):
        temp=QgsVectorLayer("Polygon",_t("Temporary area"),"memory")
        temp.setCrs(crs)
        f=QgsFeature(temp.fields())
        f.setGeometry(g)
        if not temp.dataProvider().addFeatures([f])[0]:
            self.status(_t("Could not save the sketch."))
            return
        temp.updateExtents()
        self.draft=temp
        if self.outline is None:
            self.outline=band(self.iface.mapCanvas())
        self.outline.setToGeometry(g,crs)
        if self.poly.findData(QUICK)<0:
            self.poly.addItem(temp.name(),QUICK)
        self.poly.setCurrentIndex(self.poly.findData(QUICK))
        self.fields()
        if any(it.checkState(0)==Qt.CheckState.Checked for it in self.leaves):
            self.calculate()
        else:
            self.status(_t("Outline ready. Select fields or bands and click Calculate statistics."))

    def clear_sketch(self):
        self.sketch.stop()
        if self.outline is not None:
            self.iface.mapCanvas().scene().removeItem(self.outline)
            self.outline=None
        self.draft=None
        idx=self.poly.findData(QUICK)
        if idx>=0:
            self.poly.removeItem(idx)
        self.erase.setEnabled(False)
        self.status(_t("Outline cleared. Current results remain available until the next calculation."))
