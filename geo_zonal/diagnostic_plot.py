"""Comparison and screening plots."""
from .i18n import translate as _t
import numpy as np
from .plot import fmt
from .research import COLORS


def draw(fig,ax,data,axes):
    mode=data["mode"]
    labels=data["labels"]
    if mode==11:
        names=data["names"]
        x=np.arange(len(labels))
        for name,y in zip(names,data["z"]):
            ref=name==data["ref"]
            simple=len(names)>10
            color="#cf6029" if ref else ("#7795a0" if simple else COLORS[names.index(name)])
            ax.plot(x,y,"o-",c=color,zorder=4 if ref else 2,lw=2.6 if ref else 1.3,
                    ms=5 if ref else 3.5,alpha=1 if ref or not simple else .36,
                    label=name if ref or not simple else "_nolegend_")
        ax.axhline(0,lw=.85,color="#445965",ls="--")
        ax.set_xticks(x,labels,rotation=25 if len(labels)>4 else 0,ha="right" if len(labels)>4 else "center")
        ax.legend(frameon=False,fontsize=8,loc="center left",bbox_to_anchor=(1,.5))
        axes("",_t("Standardized median (Z)"))
    elif mode==13:
        from matplotlib import colormaps
        cmap=colormaps["RdBu_r"].copy()
        cmap.set_bad("#ced6da")
        matrix=data["cor"]
        ax.grid(False)
        im=ax.imshow(np.ma.masked_invalid(matrix),cmap=cmap,vmin=-1,vmax=1,aspect="auto")
        fig.colorbar(im,ax=ax,pad=.025,label=_t("Correlation"))
        step=max(1,(len(labels)+49)//50)
        ticks=range(0,len(labels),step)
        ax.set_xticks(ticks,labels[::step],rotation=30,ha="right")
        ax.set_yticks(ticks,labels[::step])
        if len(labels)<=18:
            for (i,j),v in np.ndenumerate(matrix):
                ax.text(j,i,fmt(v,3) if np.isfinite(v) else "—",ha="center",va="center",
                        fontsize=8,color="white" if abs(v)>.60 else "#183343")
    else:
        rows=data["rows"][:40]
        pos=np.arange(len(rows))
        values=[r[1] for r in rows]
        colors=["#187a73"]*len(rows)
        lo=0
        high=max([v for v in values if v is not None]+[.01])
        if mode==12:
            lo,high=.5,1.
            ax.set_xticks(np.linspace(.5,1.,6))
            caption=_t("AUC   ·   0.5 no ordering tendency    /    1 complete separation")
        elif mode==14:
            caption=_t("Readings that changed groups (%)")
            high=min(100,max(5,high))
            if all(v==0 for v in values):
                ax.text(.5,.5,_t("Group membership stayed the same in all tests."),ha="center",va="center",
                        transform=ax.transAxes,fontsize=10,color="#18635d",
                        bbox=dict(boxstyle="round,pad=.6",fc="#edf7f5",ec="#c3e0dd"))
        else:
            high=max(high,1.1)
            ax.axvline(1,color="#6f8b92",ls="--",lw=1)
            caption=_t("Relative spread   ·   1 is the average")
        if len(data["rows"])>len(rows):
            caption+=_t("   ·   first 40 rows")
        ax.grid(False)
        ax.grid(axis="x",color="#e3ebee",lw=.7)
        ax.barh(pos,[v-lo if v is not None else 0 for v in values],left=lo,height=.58,color=colors)
        ax.set_yticks(pos,[r[0] for r in rows])
        if mode==14:
            ax.set_xticks(np.linspace(0,high,6))
        ax.set_xlim(lo,high+.21*(high-lo))
        ax.invert_yaxis()
        for j,v in enumerate(values):
            ax.text((v if v is not None else lo)+.015*(high-lo),j,
                    fmt(v,4) if v is not None else _t("No data"),va="center",fontsize=8,color="#254657")
        axes(caption,"")
