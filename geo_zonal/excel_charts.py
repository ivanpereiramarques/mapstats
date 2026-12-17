"""Excel boxplots as XY series using the same definitions as QGIS."""
from .i18n import translate as _t
from itertools import chain

MAXROW=1048576

def build_sheets(book,samples,style,selected):
    from openpyxl.styles import Font,PatternFill,Alignment,Border,Side
    from openpyxl.utils import get_column_letter as col
    if style is None:
        from .style import Appearance
        style=Appearance({s.channel.name:[s] for s in samples},load=False)
    chosen=style.visible()
    groups={key:[] for key in chosen}
    for s in samples:
        if s.channel.name in groups:
            groups[s.channel.name].append(s)
    if not chosen:
        raise ValueError(_t("Select channels for the layout."))
    area=groups[chosen[0]][selected].zone
    def page(name,title,note,width):
        sh=book.create_sheet(name)
        sh.sheet_view.showGridLines=False
        sh.sheet_properties.tabColor="107B76"
        sh.column_dimensions["A"].width=2
        for c in range(2,width+2):
            sh.column_dimensions[col(c)].width=11
        sh.row_dimensions[2].height=26
        sh.row_dimensions[4].height=30
        for n,txt in ((2,title),(3,name),(4,note)):
            sh.merge_cells(start_row=n,end_row=n,start_column=2,end_column=width+1)
            b=sh.cell(n,2,str(txt))
            b.data_type="s"
            b.font=Font(name="Calibri",size=14 if n==2 else 10,bold=n==2,color="143F52" if n==2 else "385B66")
            b.alignment=Alignment(vertical="center",wrap_text=True)
        for j in range(2,width+2):
            sh.cell(2,j).border=Border(bottom=Side(style="thin",color="348678"))
        sh.sheet_properties.pageSetUpPr.fitToPage=True
        sh.page_setup.orientation='landscape'
        sh.page_setup.fitToWidth=1
        sh.page_setup.fitToHeight=0
        sh.sheet_view.zoomScale=85
        sh.freeze_panes='B5'
        return sh

    cols=min(style.opt["columns"],len(chosen))
    panel=page(_t("By area"),_t("Distributions for {0}").format(area),
         _t("Each channel has its own scale. Edit chart titles and series in Excel. See Boxes and Plot data for chart values."),max(11,4*cols))
    compare=None if len(samples)==1 else page(_t("Comparison"),_t("Distributions by area"),
         _t("Each chart compares one variable across areas. Charts omit hidden and excluded readings. See Method for quartile calculations."),12)
    data=book.create_sheet(_t("Readings"))
    data.freeze_panes="B4"
    data.sheet_view.showGridLines=False
    data.sheet_properties.tabColor="44667A"
    data.row_dimensions[1].height=38
    data.row_dimensions[2].height=32
    data.row_dimensions[3].height=20
    from openpyxl.chart import ScatterChart,Reference,Series
    from openpyxl.chart.data_source import NumData,NumVal
    from openpyxl.chart.legend import LegendEntry
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.spreadsheet_drawing import TwoCellAnchor,AnchorMarker
    from openpyxl.drawing.line import LineProperties
    from openpyxl.chart.axis import ChartLines

    def text_cell(sh,row,c,value):
        obj=sh.cell(row,c,str(value))
        obj.data_type="s"
        return obj

    def table(name,headers,widths):
        sh=book.create_sheet(name)
        sh.freeze_panes="C2"
        sh.sheet_view.showGridLines=False
        sh.sheet_properties.tabColor="44667A"
        sh.row_dimensions[1].height=25
        for j,(title,width) in enumerate(zip(headers,widths),1):
            b=text_cell(sh,1,j,title)
            b.font=Font(name="Calibri",size=10,bold=True,color="FFFFFF")
            b.fill=PatternFill("solid",fgColor="173F52")
            b.alignment=Alignment(vertical="center")
            sh.column_dimensions[col(j)].width=width
        return sh

    fields=["Lower whisker","Q1","Median","Q3","Upper whisker","Mean"]
    boxes=table(_t("Boxes"),[_t("Channel"),_t("Area"),_t("Plot N"),*map(_t,fields),_t("Outliers")],[33,30,13,17,17,17,17,17,17,14])
    def path_sheet(i):
        return table(_t("Plot data")+(f" {i}" if i>1 else ""),
                    [_t("Channel"),_t("Area"),_t("Element"),_t("Single X"),_t("Comparison X"),_t("Value")],
                    [33,30,20,14,18,19])
    paths=path_sheet(1)
    page_no=1
    next_row=2
    opt=style.opt
    coords={}
    # Continuous path. Retraced segments stay on the box perimeter.
    outline=[(-.16,0),(.16,0),(0,0),(0,1),(-.28,1),(.28,1),(.28,3),
             (-.28,3),(-.28,1)]
    if opt["median"]:
        outline += [(-.28,2),(.28,2),(.28,3)]
    else:
        outline += [(-.28,3)]
    outline.extend([(0,3),(0,4),(-.16,4),(.16,4)])
    for group in groups.values():
        for i,s in enumerate(group):
            title=style.label(s)
            d=s.graph
            j=len(coords)+1
            if j>16384 or len(s.graph_v)>MAXROW-3:
                raise ValueError(_t("Excel limit exceeded. Select fewer areas or use Excel · tables only and CSV · readings. No series were truncated."))
            data.column_dimensions[col(j)].width=26
            for r,txt in enumerate((title,s.zone,_t("Plot N = ")+str(d["N"])),1):
                b=text_cell(data,r,j,txt)
                b.font=Font(name="Calibri",size=10,bold=r<3,color="FFFFFF" if r<3 else "153D50")
                b.fill=PatternFill("solid",fgColor=("173F52","17645D","E3F3F0")[r-1])
                b.alignment=Alignment(vertical="center",wrap_text=True,horizontal="center")
            for k,value in enumerate(s.graph_v,4):
                data.cell(k,j,float(value))
            row=j+1
            text_cell(boxes,row,1,title).font=Font(bold=True,color=style.color(s)[1:])
            text_cell(boxes,row,2,s.zone)
            boxes.cell(row,3,d["N"])
            coords[s]=[]
            if not d["N"]:
                continue
            for k,key in enumerate(fields,4):
                b=boxes.cell(row,k,float(d[key]))
                b.fill=PatternFill("solid",fgColor="EAF5F4")
                b.number_format="0.0000####"
            boxes.cell(row,10,d["Outliers"])
            # Fixed Excel ranges let a change to the median, for example,
            # move both corresponding vertices in both views of the same box.
            def part(label,entries,count,marker=None):
                nonlocal paths,page_no,next_row
                if not count:
                    return
                if next_row+count-1>MAXROW:
                    page_no+=1
                    paths=path_sheet(page_no)
                    next_row=2
                first=next_row
                next_row+=count
                xs,ys=[],[]
                for r,(offset,field,value) in enumerate(entries,first):
                    if r==first:
                        text_cell(paths,r,1,title)
                        text_cell(paths,r,2,s.zone)
                    text_cell(paths,r,3,label)
                    paths.cell(r,4,1+offset)
                    paths.cell(r,5,i%12+1+offset)
                    if field is not None:
                        paths.cell(r,6,_t("='Boxes'!${0}${1}").format(col(4 + field), row))
                    else:
                        paths.cell(r,6,float(value))
                    xs.append(offset)
                    ys.append(float(value))
                coords[s].append((paths,first,xs,ys,marker,label))
            part(_t("Box"),((x,f,d[fields[f]]) for x,f in outline),len(outline))
            if opt["mean"]:
                part(_t("Mean"),[(0,5,d["Mean"])],1,"x")
            if opt["outliers"] and d["Outliers"]:
                values=s.graph_v
                low=values[:values.searchsorted(d["Lower whisker"])]
                high=values[values.searchsorted(d["Upper whisker"],side="right"):]
                part(_t("Outlier"),((0,None,v) for v in chain(low,high)),len(low)+len(high),"circle")

    def cache(ref,vals):
        ref.numCache=NumData(formatCode="General",ptCount=len(vals),
                             pt=[NumVal(idx=k,v=v) for k,v in enumerate(vals)])

    def add(sh,group,r,c,width,alone):
        title=style.label(group[0])
        sh.row_dimensions[r].height=24
        sh.merge_cells(start_row=r,end_row=r,start_column=c,end_column=c+width-1)
        caption=(f"{group[0].zone}  ·  n = {group[0].graph['N']}" if alone else
                 _t("Comparison across areas   ·   ")+title)
        b=text_cell(sh,r,c,caption)
        b.fill=PatternFill("solid",fgColor="E6F3F2")
        b.font=Font(name="Calibri",bold=True,size=10,color="174A54")
        b.alignment=Alignment(vertical="center",horizontal="center",wrap_text=True)
        if not any(coords[s] for s in group):
            sh.cell(r+2,c,_t("No visible readings."))
            return
        chart=ScatterChart(scatterStyle="lineMarker")
        chart.title=title[:200]
        chart.varyColors=False
        chart.x_axis.axPos="b"
        chart.y_axis.axPos="l"
        chart.y_axis.tickLblPos="low"
        chart.x_axis.majorGridlines=None
        chart.y_axis.majorGridlines=ChartLines(spPr=GraphicalProperties(
            ln=LineProperties(solidFill="E1EAED",w=8000)))
        chart.x_axis.scaling.min=0.32 if alone else 0
        chart.x_axis.scaling.max=1.68 if alone else len(group)+1
        chart.x_axis.majorUnit=1
        chart.x_axis.crosses="min"
        chart.y_axis.crosses="min"
        chart.x_axis.tickLblPos="none" if alone else "low"
        chart.x_axis.numFmt=f'[=0]"";[={len(group)+1}]"";0'
        if alone:
            chart.legend=None
        else:
            chart.legend.position="b"
        for n,s in enumerate(group,1):
            color=style.color(s)[1:].upper()
            for src,start,xs,ys,marker,what in coords[s]:
                end=start+len(ys)-1
                xr=Reference(src,min_col=4 if alone else 5,min_row=start,max_row=end)
                yr=Reference(src,min_col=6,min_row=start,max_row=end)
                label=s.zone if alone else f"{n}  {s.zone}"
                ser=Series(yr,xr,title=(f"{what} · " if marker else "")+label[:190])
                ser.smooth=False
                cache(ser.xVal.numRef,[n+x for x in xs])
                cache(ser.yVal.numRef,ys)
                if marker:
                    ser.graphicalProperties.line.noFill=True
                    ser.marker.symbol=marker
                    ser.marker.size=6 if marker=="x" else 4
                    ser.marker.graphicalProperties.solidFill="FFFFFF"
                    ser.marker.graphicalProperties.line.solidFill=color
                    if not alone:
                        chart.legend.legendEntry.append(LegendEntry(idx=len(chart.series),delete=True))
                else:
                    ser.marker.symbol="none"
                    ser.graphicalProperties.line.solidFill=color
                    ser.graphicalProperties.line.width=round(opt["weight"]*12700)
                chart.series.append(ser)
        chart.anchor=TwoCellAnchor(_from=AnchorMarker(col=c-1,row=r,colOff=14000),
                                   to=AnchorMarker(col=c+width-2,row=r+18,colOff=660000))
        sh.add_chart(chart)
    row=6
    for k,(key,group) in enumerate(groups.items()):
        add(panel,[group[selected]],6+k//cols*21,2+k%cols*4,5 if compare is None else 4,True)
        if compare is None:
            continue
        for i in range(0,len(group),12):
            add(compare,group[i:i+12],row,2,12,False)
            row+=21
