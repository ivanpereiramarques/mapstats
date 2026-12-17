"""Independent distributions by zone and variable. Source data stay unchanged."""
from .i18n import translate as _t, ENGLISH
from dataclasses import dataclass
import numpy as np

COLUMNS = ["N", "Mean", "Median", "SD", "Minimum", "P05", "Q1", "Q3", "P95",
           "Maximum", "IQR", "MAD", "P10", "P90", "Lower whisker", "Upper whisker", "Outliers"]
COLUMN_LABELS = [_t(key) for key in COLUMNS]
STATES = (_t("Included"), _t("Hidden from plot"), _t("Excluded from analysis"))


def describe(v):
    if not len(v):
        return dict(zip(COLUMNS, [0] + [None] * (len(COLUMNS) - 1)))
    p5, p10, q1, median, q3, p90, p95 = np.percentile(v, [5, 10, 25, 50, 75, 90, 95])
    iqr = q3 - q1
    # v is sorted. For very small samples a quartile can be interpolated.
    lo, hi = v.searchsorted(q1 - 1.5*iqr), v.searchsorted(q3 + 1.5*iqr, side="right")
    return dict(zip(COLUMNS, [len(v), float(v.mean()), float(median), float(v.std()),
           float(v[0]), float(p5), float(q1), float(q3), float(p95), float(v[-1]),
           float(iqr), float(np.median(np.abs(v-median))), float(p10), float(p90),
           float(v[lo]), float(v[hi-1]), int(lo + len(v) - hi)]))


@dataclass
class Channel:
    layer: object
    key: object
    name: str
    raster: bool
    crs: object
    unit: str = ""
    grid: object = None
    calc: object = None

    @property
    def label(self):
        return self.name + (f" ({self.unit})" if self.unit else "")


class Sample:
    def __init__(self, zone, channel, values, ids, xs=None, ys=None, missing=0):
        self.zone, self.channel, self.missing = zone, channel, int(missing)
        ix = np.argsort(values, kind="stable")
        self.v = np.asarray(values, dtype="float64")[ix]
        self.ids = np.asarray(ids, dtype="int64")[ix]
        self.xs = None if xs is None else np.asarray(xs)[ix]
        self.ys = None if ys is None else np.asarray(ys)[ix]
        self.state = np.zeros(len(ix), dtype=np.uint8)
        self.recalculate()

    def recalculate(self):
        self.excluded = int(np.count_nonzero(self.state == 2))
        self.hidden = int(np.count_nonzero(self.state == 1))
        self.active = self.state != 2
        self.stats = describe(self.v[self.active] if self.excluded else self.v)
        self.shown = np.flatnonzero(self.state == 0) if self.excluded or self.hidden else None
        self.graph_v = self.v if self.shown is None else self.v[self.shown]
        self.graph = describe(self.graph_v) if self.hidden else self.stats

    def nearest(self, value):
        if not len(self.graph_v):
            return None
        i = int(self.graph_v.searchsorted(value))
        if i == len(self.graph_v) or (i and abs(self.graph_v[i-1]-value) <= abs(self.graph_v[i]-value)):
            i -= 1
        return i if self.shown is None else int(self.shown[i])

    def extreme(self, high):
        if not self.stats["N"]:
            return None
        if high:
            return len(self.v) - 1 - int(np.argmax(self.active[::-1]))
        return int(np.argmax(self.active))

    def adjacent(self, i, higher):
        """Next distinct sample value without wrapping at the extremes."""
        if i<0 or i>=len(self.v) or not self.stats["N"]:
            return None
        if higher:
            k=int(self.v.searchsorted(self.v[i],side="right"))
            while k<len(self.v) and not self.active[k]:
                k+=1
            return k if k<len(self.v) else None
        k=int(self.v.searchsorted(self.v[i]))-1
        while k>=0 and not self.active[k]:
            k-=1
        return k if k>=0 else None

    def location(self, i):
        k = int(self.ids[i])
        if self.channel.raster:
            g = self.channel.grid
            r, c = divmod(k, g.nx)
            return (f"R{r+1} C{c+1}" if ENGLISH else f"L{r+1} C{c+1}", g.left+(c+.5)*g.dx, g.top-(r+.5)*g.dy)
        return (f"FID {k}", float(self.xs[i]), float(self.ys[i]))

    def record(self, i):
        if i is None:
            return [None]*4
        return [float(self.v[i]), *self.location(i)]

    def set_state(self, i, state):
        self.state[i] = state
        self.recalculate()


def bounds(sample, method):
    s = sample.stats
    if not s["N"]:
        raise ValueError(_t("No valid reference observations."))
    if method == 0:
        return s["P05"], s["P95"]
    if method == 1:
        return s["Q1"], s["Q3"]
    if method == 2:
        return s["Mean"] - s["SD"], s["Mean"] + s["SD"]
    return s["Minimum"], s["Maximum"]


def match(arrays, ranges):
    """Inclusive simultaneous ranges. Any invalid cell rules out the match."""
    if not arrays or len(arrays) != len(ranges):
        raise ValueError(_t("Choose at least one band and its limits."))
    valid = np.ones(arrays[0].shape, dtype=bool)
    for a, (lo, hi) in zip(arrays, ranges):
        if not np.isfinite([lo, hi]).all() or lo > hi:
            raise ValueError(_t("Enter finite limits with minimum ≤ maximum."))
        valid &= np.isfinite(a) & (a >= lo) & (a <= hi)
    return valid
