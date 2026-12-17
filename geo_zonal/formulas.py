"""Evaluate arithmetic expressions by walking a restricted syntax tree with NumPy."""
from .i18n import translate as _t
import ast
from dataclasses import dataclass,field
import numpy as np

FUNCS={"sqrt":np.sqrt,"ln":np.log,"log10":np.log10,"abs":np.abs,"exp":np.exp}
OPS={ast.Add:np.add,ast.Sub:np.subtract,ast.Mult:np.multiply,ast.Div:np.divide,ast.Pow:np.power}
LETTERS="ABCDEFGH"

class Formula:
    def __init__(self,text,epsilon=0):
        self.text=text.strip()
        self.epsilon=float(epsilon)
        if not 0<=self.epsilon<np.inf:
            raise ValueError(_t("Enter a finite, nonnegative division threshold."))
        if not self.text or len(self.text)>320:
            raise ValueError(_t("Use 1 to 320 characters in the expression."))
        try:
            self.root=ast.parse(self.text.replace("^","**"),mode="eval").body
        except (SyntaxError,ValueError,RecursionError) as exc:
            raise ValueError(_t("Check parentheses, operators and decimal points.")) from exc
        if sum(1 for _ in ast.walk(self.root))>160:
            raise ValueError(_t("Simplify the expression."))
        self.names=set()
        self.check(self.root)
        if not self.names:
            raise ValueError(_t("Use at least one variable from A to H."))

    def check(self,x):
        if isinstance(x,ast.Name) and x.id in list(LETTERS):
            self.names.add(x.id)
        elif isinstance(x,ast.Constant) and type(x.value) in (float,int):
            try:
                if np.isfinite(float(x.value)):
                    return
            except OverflowError:
                pass
            raise ValueError(_t("Constant outside the numeric range."))
        elif isinstance(x,ast.UnaryOp) and isinstance(x.op,(ast.USub,ast.UAdd)):
            self.check(x.operand)
        elif isinstance(x,ast.BinOp) and type(x.op) in OPS:
            self.check(x.left)
            self.check(x.right)
        elif (isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id in FUNCS
              and len(x.args)==1 and not x.keywords):
            self.check(x.args[0])
        else:
            raise ValueError(_t("Use A to H, numbers, + − * / ^, sqrt, abs, ln, log10 or exp."))

    def compute(self,values):
        arrays={k:np.asarray(values[k],dtype=float) for k in self.names}
        def visit(x):
            if isinstance(x,ast.Name):
                return arrays[x.id]
            if isinstance(x,ast.Constant):
                return float(x.value)
            if isinstance(x,ast.UnaryOp):
                a=visit(x.operand)
                return -a if isinstance(x.op,ast.USub) else a
            if isinstance(x,ast.Call):
                out=FUNCS[x.func.id](visit(x.args[0]))
            else:
                a,b=visit(x.left),visit(x.right)
                if isinstance(x.op,ast.Div):
                    b=np.where(np.abs(b)<=self.epsilon,np.nan,b)
                out=OPS[type(x.op)](a,b)
                if isinstance(x.op,ast.Pow):
                    out=np.where(np.isfinite(a)&np.isfinite(b),out,np.nan)
            return np.where(np.isfinite(out),out,np.nan)
        with np.errstate(all="ignore"):
            out=visit(self.root)
            valid=np.isfinite(out)
            for a in arrays.values():
                valid=valid & np.isfinite(a)
            return np.where(valid,out,np.nan)

@dataclass
class Definition:
    name:str
    formula:Formula
    refs:dict
    unit:str=""
    adjustment:int=0
    target:float=.01
    letters:str=""

ADJUSTMENTS=[_t("No adjustment"),_t("Additive shift · raise the minimum"),_t("Floor · replace lower values"),
             _t("Mask · discard lower values"),_t("Add a constant")]

@dataclass
class Adjustment:
    mode:int
    target:float
    letters:str
    minima:dict=field(default_factory=dict)

    def __post_init__(self):
        if not np.isfinite(self.target) or self.mode not in range(len(ADJUSTMENTS)):
            raise ValueError(_t("Check the adjustment amount."))

    def shift(self,k):
        return max(0.,self.target-self.minima[k])

    def apply(self,k,v):
        if not self.mode or k not in self.letters:
            return v
        if self.mode==1:
            # Subtract first so that the minimum lands exactly on the target.
            if self.minima[k]<self.target:
                return (v-self.minima[k])+self.target
            return v
        if self.mode==2:
            return np.maximum(v,self.target)
        if self.mode==3:
            return np.where(v>=self.target,v,np.nan)
        return v+self.target

    def report(self):
        if not self.mode:
            return ""
        desc=_t(", {0} {1:g} for {2}").format(ADJUSTMENTS[self.mode], self.target, self.letters)
        if self.mode==1:
            desc+=_t(", source minimum and shift ") + ", ".join(
                _t("{0} min. {1:.12g} + {2:.12g}").format(k, self.minima[k], self.shift(k)) for k in self.letters)
        return desc

def prepare(channels):
    """Scan each band and point layer once. Use the same adjustment across zones."""
    from .spatial import read,TILE
    from qgis.core import QgsFeatureRequest,NULL
    sources={}
    for ch in channels:
        if not ch.calc or ch.calc[3].mode!=1:
            continue
        _,inputs,_,adjustment=ch.calc
        for k in adjustment.letters:
            c=inputs[k]
            sources.setdefault(c.layer.id(),{}).setdefault(c.key,[]).append((c,k,adjustment))
    for lid,fields in sources.items():
        channel=next(iter(fields.values()))[0][0]
        layer=channel.layer
        minima=dict.fromkeys(fields,np.inf)
        if channel.raster:
            for key,targets in fields.items():
                c=targets[0][0]
                grid=c.grid
                for y in range(0,grid.ny,TILE):
                    for x in range(0,grid.nx,TILE):
                        values=read(c,x,y,min(TILE,grid.nx-x),min(TILE,grid.ny-y))
                        if np.isfinite(values).any():
                            minima[key]=min(minima[key],float(np.nanmin(values)))
                        yield _t("Minimum for {0} · row {1}/{2}").format(c.name, y + 1, grid.ny)
        else:
            req=QgsFeatureRequest()
            req.setSubsetOfAttributes(list(fields),layer.fields())
            for j,feat in enumerate(layer.getFeatures(req)):
                if j%3000==0:
                    yield _t("Minima for {0} · {1:,} records").format(layer.name(), j)
                if not feat.hasGeometry() or feat.geometry().isEmpty():
                    continue
                for key in fields:
                    v=feat[key]
                    if v is not None and v!=NULL and np.isfinite(float(v)):
                        minima[key]=min(minima[key],float(v))
        for key,targets in fields.items():
            if not np.isfinite(minima[key]):
                raise ValueError(_t("No valid minimum for {0} · {1}.").format(layer.name(), key))
            for c,k,adjustment in targets:
                adjustment.minima[k]=minima[key]

def bind(definition,project):
    from .stats import Channel,Sample
    from .spatial import Grid
    from .raster_search import choose,Sampler
    inputs={}
    for letter,(lid,key,raster) in definition.refs.items():
        layer=project.mapLayer(lid)
        if layer is None or not layer.isValid():
            raise ValueError(_t("{0} · missing source for {1}. Check the formula.").format(definition.name, letter))
        if raster and not 1<=key<=layer.bandCount() or not raster and layer.fields().indexFromName(key)<0:
            raise ValueError(_t("{0} · check variable {1}.").format(definition.name, letter))
        inputs[letter]=Channel(layer,key,f"{layer.name()} · {key}",raster,layer.crs(),
                               grid=Grid.read(layer) if raster else None)
    base=next(iter(inputs.values()))
    if any(c.raster!=base.raster or (not c.raster and c.layer.id()!=base.layer.id()) for c in inputs.values()):
        raise ValueError(_t("Combine raster bands or fields from one point layer."))
    readers={}
    if base.raster:
        base=choose(list(inputs.values()))
        for k,c in inputs.items():
            readers[k]=Sampler(Sample("",c,[],[]),base.grid,base.crs,0)
    result=Channel(base.layer,definition.name,definition.name,base.raster,base.crs,definition.unit,base.grid)
    letters=definition.letters or "".join(sorted(inputs))
    if set(letters)-set(inputs):
        raise ValueError(_t("Adjust only letters used in the expression."))
    result.calc=(definition.formula,inputs,readers,Adjustment(definition.adjustment,definition.target,letters))
    return result

def source_keys(channels):
    return sorted({c.key for ch in channels for c in (ch.calc[1].values() if ch.calc else [ch])})

def point_value(ch,feat):
    from qgis.core import NULL
    def read(key):
        value=feat[key]
        return np.nan if value is None or value==NULL else float(value)
    if not ch.calc:
        return read(ch.key)
    formula,inputs,_,adjustment=ch.calc
    return float(formula.compute({k:adjustment.apply(k,read(c.key)) for k,c in inputs.items()}))

def raster_value(ch,x,y,w,h):
    from .spatial import Grid
    formula,inputs,readers,adjustment=ch.calc
    for c in inputs.values():
        if c.layer.crs()!=c.crs or Grid.read(c.layer)!=c.grid:
            raise ValueError(_t("The grid for {0} changed. Recalculate statistics.").format(c.name))
    return formula.compute({k:adjustment.apply(k,r.get(x,y,w,h)) for k,r in readers.items()})

def provenance(ch):
    if not ch.calc:
        return ""
    formula,inputs,_,adjustment=ch.calc
    detail=", ".join(f"{k} = {c.name}" for k,c in inputs.items())
    return _t("{0} = {1} ({2}, division threshold {3:g}{4})").format(ch.name, formula.text, detail, formula.epsilon, adjustment.report())
