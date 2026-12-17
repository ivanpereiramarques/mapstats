"""Plots for the methods introduced in version 0.4."""
from .i18n import translate as _t
import numpy as np
from .contacts import COLORS,contrast_color
from .plot import fmt

def advanced_figure(fig,ax,data,axes):
    mode=data["mode"]
    if mode==6:
        ax.grid(False)
        if data["display"]==1:
            from matplotlib.colors import LinearSegmentedColormap
            values=np.asarray([[v[6] for v in r] for r in data["profiles"]],float).T
            y=np.arange(-data["count"],data["count"]+1)*data["width"]
            cmap=LinearSegmentedColormap.from_list("lago",["#212e59","#186c87","#22a58e","#a4d876","#ffe484"])
            cmap.set_bad("#c9cfd1")
            plot=ax.pcolormesh(data["dist"],y,np.ma.masked_invalid(values),cmap=cmap,shading="flat",rasterized=True)
            channel=data["labels"][0]
            fig.colorbar(plot,ax=ax,pad=.02,label=_t("Median · ")+(channel if len(channel)<25 else channel[:21]+"…"))
            ax.axhline(0,c="white",lw=1.5,ls="--")
            for r,prev in zip(data["summary"][1:],data["summary"]):
                if r[1]!=prev[1]:
                    ax.axvline(r[2],color="#162939",lw=1,ls=":")
            axes(_t("Cumulative distance along boundary (m)"),_t("Distance to edge (m)"))
        else:
            import shapely
            from matplotlib.collections import LineCollection
            from matplotlib.lines import Line2D
            lines=[]
            colors=[]
            limit=max((abs(r[8]) for r in data["summary"] if r[8] is not None),default=0)
            for line,record in zip(data["segments"],data["summary"]):
                for part in shapely.get_parts(line):
                    lines.append(shapely.get_coordinates(part))
                    colors.append(COLORS[contrast_color(record[8],limit)])
            ax.set_facecolor("#f4f6f7")
            ax.add_collection(LineCollection(lines,colors="#7a8791",linewidths=5.4))
            ax.add_collection(LineCollection(lines,colors=colors,linewidths=4.4))
            ax.autoscale_view()
            ax.set_aspect("equal",adjustable="datalim")
            ax.ticklabel_format(useOffset=False,style="plain")
            handles=[Line2D([0],[0],lw=4,color=COLORS[i],label=title) for i,title in
                     [(1,_t("Higher outside")),(4,_t("Equal")),(7,_t("Higher inside")),(0,_t("Too few readings"))]]
            ax.legend(handles=handles,loc="center left",bbox_to_anchor=(1,.5),frameon=False,fontsize=8,
                      title=_t("Max. |Δ| ")+fmt(limit,4),title_fontsize=9)
            axes("E (m) · "+data["metric"].authid(),"N (m)")
    elif mode==7:
        d=data["series"][0]
        values=d.values
        if len(values)>60000:
            values=values[np.random.default_rng(42).choice(len(values),60000,replace=False)]
        ax.axvline(0,lw=.7,color="#8dabb4")
        ax.axhline(0,lw=.7,color="#8dabb4")
        ax.scatter(values[:,0],values[:,1],s=8,alpha=.45,c="#167e76",linewidths=0)
        axes(*data["axes"][:2])
    elif mode==8 and data["display"]==2:
        from .research import COLORS as palette
        from .populations import subsample
        block=data["series"][0]
        ix=subsample(len(block),60000)
        x=block.values[ix,0]
        y=block.values[ix,1] if len(data["labels"])>1 else 100*block.probs[ix].max(1)
        for j in range(1,data["gmm"]["k"]+1):
            sel=block.classes[ix]==j
            ax.scatter(x[sel],y[sel],s=12 if len(x)<2000 else 6,c=palette[j-1],
                       alpha=.64,linewidths=0,label=_t("Group {0}").format(j),rasterized=True)
        weak=data["uncertain"][ix]
        if weak.any():
            ax.scatter(x[weak],y[weak],s=20,facecolors="none",edgecolors="#17212a",
                       linewidths=.55,label=_t("Below 70%"),rasterized=True)
        ax.legend(loc="center left",bbox_to_anchor=(1,.5),frameon=False,fontsize=8,
                  title=_t("Up to 60,000 points") if len(block)>len(ix) else None,title_fontsize=8)
        axes(data["labels"][0],data["labels"][1] if len(data["labels"])>1 else _t("Highest probability (%)"))
    elif mode==8:
        g=data["gmm"]
        x=[r[0] for r in g["models"]]
        y=[np.nan if r[3] is None else r[3]-g["bic"] for r in g["models"]]
        ax.plot(x,y,"o-",color="#166f71",lw=1.8,ms=5)
        ax.scatter([g["k"]],[0],s=70,c="#cc612f",zorder=4,label=_t("Lowest BIC · {0} component(s)").format(g['k']))
        ax.legend(frameon=False,fontsize=9)
        ax.set_xticks(x)
        axes(_t("Number of components"),_t("Δ BIC from minimum"))
    elif mode==9:
        centers,pdf=data["centers"],data["pdf"]
        if len(centers)==1:
            ax.fill_between(centers[0],pdf,color="#a6dbcf")
            ax.plot(centers[0],pdf,color="#11776f",lw=2)
            axes(data["labels"][0],_t("Density"))
        else:
            ax.grid(False)
            x,y=data["kde_edges"]
            img=ax.imshow(pdf.T,extent=[x[0],x[-1],y[0],y[-1]],aspect="auto",origin="lower",cmap="viridis")
            fig.colorbar(img,ax=ax,label=_t("Density"),pad=.02)
            axes(*data["labels"])
    elif mode==10:
        x=[r[0] for r in data["rows"]]
        y=np.array([r[1] for r in data["rows"]],float)
        ax.bar(x,y,color=["#ce652f" if j==np.nanargmax(y) else "#137770" for j in range(len(x))],width=.57)
        ax.axhline(0,lw=.8,color="#58727c")
        ax.set_xticks(x)
        axes(_t("K-means groups"),_t("Mean silhouette"))
