"""Standalone local report with no scripts, external links or auxiliary files."""
from .i18n import translate as _t
import base64
from datetime import datetime
from html import escape
from io import BytesIO
import os
from pathlib import Path
import tempfile
import numpy as np
from .analysis_plot import figure
from .learn import QUESTIONS
from .guide import METHODS,REVIEW
from .plot import fmt

LIMIT=3000
STYLE="""
*{box-sizing:border-box}body{font:15px/1.52 'Segoe UI',sans-serif;color:#183445;background:#eef3f4;margin:0}
main{width:min(1180px,96%);margin:2rem auto;background:white;padding:3% 4%}
header{border-top:6px solid #12766f;padding:20px 0;border-bottom:1px solid #cedbdd}
small{font-weight:600;letter-spacing:.08em;color:#136e69}h1,h2,h3{line-height:1.22}
h1{margin:.5rem 0;font-size:30px}h2{font-size:23px;margin:.5rem 0}h3{font-size:17px;margin:1.5rem 0 .5rem}
section{margin-top:2rem;border-bottom:1px solid #d5dfe2;padding-bottom:2rem}
p{max-width:100ch;white-space:pre-line;overflow-wrap:anywhere}figure{margin:1rem 0;text-align:center}
img{max-width:100%;max-height:85vh;object-fit:contain}
div{overflow:auto}table{width:100%;font-size:13px;font-variant-numeric:tabular-nums;border-collapse:collapse}
th,td{padding:7px 10px;text-align:right;border-bottom:1px solid #dae6e8}
th{color:#fff;background:#1b4956}th:first-child,td:first-child{text-align:left}
tr:nth-child(even){background:#f0f6f6}aside{padding:12px 16px;background:#e3f3ee;border-left:4px solid #168177}
footer{color:#496573;font-size:13px;margin-top:2rem}
@media print{body{background:white;font-size:10pt}main{margin:0;padding:0;width:100%}
div{overflow:visible}section+section{break-before:page}
table{font-size:7pt;table-layout:fixed}td,th{overflow-wrap:anywhere;padding:3px}th{background:white;color:#183445}
tr,h2,h3,figure{break-inside:avoid}h2,h3{break-after:avoid}img{max-height:145mm}}
"""

def text(value):
    if value is None:
        return "—"
    if isinstance(value,float):
        return fmt(value,7)
    return escape(str(value))

def make_table(headers,rows):
    def line(tag,values):
        return "<tr>"+"".join(f"<{tag}>{text(v)}</{tag}>" for v in values)+"</tr>"
    return ("<div><table><thead>"+line("th",headers)+"</thead><tbody>"+
            "".join(line("td",r) for r in rows)+"</tbody></table></div>")

def synopsis(data):
    mode=data["mode"]
    rows=data["rows"]
    if mode==15:
        usable=[r for r in rows if r[1] is not None]
        if not usable:
            return _t("Too few complete readings for comparison. Check the table.")
        first=usable[0]
        if len(usable)==1:
            return _t("Only one area had enough readings. Add areas to compare spread.")
        if all(np.isclose(r[1],first[1]) for r in usable):
            return _t("All areas with enough readings had the same relative spread.")
        info=_t("{0} had the largest relative spread ({1}).").format(first[0], fmt(first[1], 4))
        if first[7] is not None:
            info+=_t(" In this area, {0}% of neighboring points belonged to the same group, compared with {1}% expected by chance.").format(fmt(first[7], 4), fmt(first[8], 4))
        return info
    if mode==8:
        sizes=", ".join(_t("{0} with {1} readings").format(r[0], r[1]) for r in data["groups"][1])
        return data["info"]+" "+sizes+"."
    if mode==12:
        return data["info"]+_t(" A is the first area in the title and B is the second.")
    if mode==13:
        cols=data["labels"]
        pairs=[(abs(v),v,i,j) for (i,j),v in np.ndenumerate(data["cor"]) if i<j and np.isfinite(v)]
        if pairs:
            _,v,i,j=max(pairs)
            return _t("Across {0}, the strongest correlation in absolute terms was between {1} and {2} ({3}).").format(data['info'].split(' · ')[0], cols[i], cols[j], fmt(v, 4))
    if mode==6 and data.get("display") in (1,2) and data.get("segmented"):
        valid=[r for r in data["summary"] if r[8] is not None]
        if valid:
            top=max(valid,key=lambda r:abs(r[8]))
            return (data["info"]+_t(". Segment {0} showed the largest absolute contrast. The inside median minus the outside median was {1}.").format(top[0], fmt(top[8], 5)))
    return data["info"]

def capture(panel):
    data=panel.analysis_result if panel.tabs.currentIndex()==3 else None
    stats=[]
    for samples in panel.results.values():
        for s in samples:
            if len(stats)>=LIMIT:
                break
            stats.append([panel.style_spec.label(s),s.zone,*[s.stats[k] for k in ("N","Median","Q1","Q3","Mean","SD")],
                          s.missing,s.hidden,s.excluded])
    report=dict(title=_t("Statistics by area"),method=panel.description,stats=stats,
                count=sum(len(g) for g in panel.results.values()),date=datetime.now().strftime("%d/%m/%Y %H:%M"))
    if not data:
        # Export just the boxplot, excluding controls.
        if panel.current:
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/"box.png"
                panel.chart.save(str(path))
                report["image"]=base64.b64encode(path.read_bytes()).decode("ascii")
                report["title"]="Boxplots · "+panel.var.currentText()
                report["note"]=_t("Median and quartiles by area. Whiskers reach the most extreme observations within 1.5 interquartile ranges of either edge of the box.")
        return report
    fig,_=figure(data)
    try:
        buf=BytesIO()
        dpi=min(150,int(np.sqrt(14000000/np.prod(fig.get_size_inches()))))
        fig.savefig(buf,format="png",dpi=dpi,facecolor="white",bbox_inches="tight")
        png=base64.b64encode(buf.getvalue()).decode("ascii")
    finally:
        fig.clear()
    title=data["title"]
    if data["mode"] in (6,8):
        title+=" · "+panel.presentation.currentText()
        if data.get("selected_segment"):
            title+=_t(" · Segment {0}").format(data['selected_segment'])
    question,answer=QUESTIONS[data["mode"]]
    report.update(title=title,image=png,method=data["method"],note=synopsis(data),
                  question=question,answer=answer,details=METHODS[data["mode"]],
                  headers=data["headers"],rows=data["rows"][:LIMIT],total=len(data["rows"]))
    return report

def render(reports):
    pieces=[_t("<!doctype html><html lang=\"en\"><meta charset=\"utf-8\">"),
        """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">""",
        _t("<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>MapStats · Report</title>"),
        '<style>'+STYLE+_t("</style><main><header><small>MAPSTATS  /  0.6.1</small><h1>Spatial analysis report</h1>"),
        _t("<span>Generated on ")+datetime.now().strftime(_t("%Y-%m-%d at %H:%M"))+'</span></header>']
    for i,(name,r) in enumerate(reports,1):
        pieces.extend([f"<section><small>{i:02d} &nbsp; {text(name)} &nbsp; · &nbsp; {text(r['date'])}</small>",
                       "<h2>"+text(r["title"])+"</h2>"])
        if r.get("note"):
            pieces.append("<aside>"+text(r["note"])+"</aside>")
        if r.get("image"):
            img=r["image"]
            if base64.b64decode(img,validate=True).startswith(b"\x89PNG\r\n\x1a\n"):
                pieces.append('<figure><img alt="'+text(r["title"])+'" src="data:image/png;base64,'+img+'"></figure>')
        if "rows" in r:
            pieces.extend([_t("<h3>Results</h3>"),make_table(r["headers"],r["rows"])])
            if len(r["rows"])<r["total"]:
                pieces.append(_t("<p>First {0} of {1} rows. Export the CSV from the panel for all rows.</p>").format(len(r['rows']), text(r['total'])))
            pieces.extend(["<h3>"+text(r["question"])+"</h3>","<p>"+text(r["answer"])+"</p>"])
        pieces.extend([_t("<h3>Data and method</h3>"),"<p>"+text(r["method"])+"</p>",
                       "<p>"+text(r.get("details",""))+"</p>",_t("<h3>Input statistics</h3>"),
                       make_table([_t("Channel"),_t("Area"),"N",_t("Median"),"Q1","Q3",_t("Mean"),_t("SD"),_t("Nulls"),_t("Hidden"),_t("Excluded")],r["stats"])])
        if len(r["stats"])<r["count"]:
            pieces.append(_t("<p>First {0} of {1} area and channel combinations.</p>").format(len(r['stats']), text(r['count'])))
        pieces.append("</section>")
    return "".join(pieces)+"<footer>"+text(REVIEW)+_t(" These results are exploratory. Check them against independent evidence.</footer></main></html>")

def write_report(path,reports):
    html=render(reports)
    fd,tmp=tempfile.mkstemp(dir=str(Path(path).parent))
    try:
        with os.fdopen(fd,"w",encoding="utf8") as stream:
            stream.write(html)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
