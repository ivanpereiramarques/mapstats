"""Vector boxplot with selection of the nearest observation in each row."""
from .i18n import translate as _t, DECIMAL
import numpy as np
from qgis.PyQt.QtCore import Qt, QPointF, QRectF, QSize, pyqtSignal
from qgis.PyQt.QtGui import QPainter,QColor,QPen,QFont,QImage,QFontMetrics
from qgis.PyQt.QtWidgets import QWidget,QToolTip


def fmt(v, digits=7):
    if v is None:
        return "—"
    return format(v,f".{digits}g").replace(".",DECIMAL)


class BoxPlot(QWidget):
    picked = pyqtSignal(int,int)
    TOP, STEP = 40, 40

    def __init__(self):
        super().__init__()
        self.groups = []
        self.selected = (-1,-1)
        self.setMouseTracking(True)
        self.setMinimumWidth(500)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self,event):
        p=QPainter(self)
        try:
            p.setClipRect(event.rect())
            self.draw(p,self.width(),self.height(),True)
        finally:
            p.end()

    def save(self,path,single=None):
        w,h=max(1000,self.minimumWidth(),self.width()),self.minimumHeight()
        if single is not None:
            w,h=(360,520) if self.vertical else (620,200)
        elif self.vertical and not self.by_area:
            h=max(352,h)
        if path.lower().endswith(".svg"):
            from qgis.PyQt.QtSvg import QSvgGenerator
            obj=QSvgGenerator()
            obj.setFileName(path)
            obj.setSize(QSize(w,h))
            obj.setViewBox(QRectF(0,0,w,h))
            factor=1
        else:
            factor=2
            obj=QImage(w*factor,h*factor,QImage.Format.Format_ARGB32)
            if obj.isNull():
                raise ValueError(_t("Image too large. Use SVG."))
            obj.fill(0)
        painter=QPainter(obj)
        if not painter.isActive():
            raise ValueError(_t("Could not save the plot."))
        try:
            painter.scale(factor,factor)
            self.draw(painter,w,h,False,single)
        finally:
            painter.end()
        if factor==2 and not obj.save(path,"PNG"):
            raise ValueError(_t("Could not save the PNG."))

