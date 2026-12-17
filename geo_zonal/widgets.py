"""Shared controls and an on-demand model for individual readings."""
from .i18n import translate as _t
from qgis.PyQt.QtCore import Qt, QAbstractTableModel, QModelIndex
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel, QPushButton,
                                 QTableWidget, QTableWidgetItem, QHeaderView)
from .plot import fmt
from .stats import STATES

ROLE=Qt.ItemDataRole.UserRole
CHECK=Qt.CheckState.Checked
OFF=Qt.CheckState.Unchecked
EDIT=Qt.ItemFlag.ItemIsEditable
STRETCH=QHeaderView.ResizeMode.Stretch
FIT=QHeaderView.ResizeMode.ResizeToContents


def button(title,func,tip="",primary=False):
    btn=QPushButton(title)
    btn.setToolTip(tip or title)
    btn.clicked.connect(lambda _=False: func())
    if primary:
        btn.setStyleSheet("QPushButton{background:#12695f;color:white;border-radius:4px;padding:6px 15px;font-weight:600} QPushButton:hover{background:#0d544e} QPushButton:disabled{background:#819c9a}")
    return btn


def row(layout,*items):
    h=QHBoxLayout()
    h.setSpacing(7)
    for item in items:
        if item is None:
            h.addStretch()
        elif isinstance(item,str):
            h.addWidget(QLabel(item))
        elif isinstance(item,tuple):
            h.addWidget(*item)
        else:
            h.addWidget(item)
    layout.addLayout(h)
    return h


def setup_table(t):
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(24)
    t.horizontalHeader().setMinimumSectionSize(65)
    return t


def table(headers):
    t=setup_table(QTableWidget(0,len(headers)))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setSectionResizeMode(FIT)
    return t


def cell(value,editable=False):
    item=QTableWidgetItem(value if isinstance(value,str) else fmt(value,9))
    if not editable:
        item.setFlags(item.flags() & ~EDIT)
    if not isinstance(value,str):
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    item.setToolTip(item.text())
    return item


class Readings(QAbstractTableModel):
    cols=[_t("Value"),_t("Location"),"X","Y",_t("Status")]
    sample=None

    def load(self,sample):
        self.beginResetModel()
        self.sample=sample
        self.endResetModel()

    def rowCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() or self.sample is None else len(self.sample.v)

    def columnCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.cols)

    def headerData(self,i,orientation,role):
        if role==Qt.ItemDataRole.DisplayRole and orientation==Qt.Orientation.Horizontal:
            return self.cols[i]

    def data(self,index,role):
        if not index.isValid() or self.sample is None:
            return None
        i,j=index.row(),index.column()
        s=self.sample
        if role==Qt.ItemDataRole.DisplayRole:
            if j==0:
                return fmt(s.v[i],12)
            if j==4:
                return STATES[s.state[i]]
            v=s.location(i)[j-1]
            return v if isinstance(v,str) else fmt(v,13)
        if role==Qt.ItemDataRole.ForegroundRole and s.state[i]:
            return QColor("#bf6829" if s.state[i]==1 else "#cd4242")
