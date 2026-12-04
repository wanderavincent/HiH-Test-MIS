"""Shared logic: periods, time-phased expectations, aggregation and status.

The MIS page and the Power BI CSVs both use the numbers this module produces
(data/mis.json and data/csv/progress.csv), so the maths lives in exactly one place.
"""
import datetime as dt
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = json.load(open(os.path.join(ROOT, "config", "registry.json"), encoding="utf-8"))
CFG = REG["config"]
INDS = {i["code"]: i for i in REG["indicators"]}

START = dt.date.fromisoformat(CFG["start_date"])
MILESTONE_DATE = dt.date.fromisoformat(CFG["milestone_date"])
TARGET_DATE = dt.date.fromisoformat(CFG["target_date"])
ON_TRACK, WATCH = CFG["status_rules"]["on_track"], CFG["status_rules"]["watch"]

STATUS_LABEL = {
    "on_track": "On track", "watch": "Watch", "off_track": "Off track", "target_met": "Target met",
    "no_data": "No data yet", "baseline_tbd": "Baseline TBD", "target_tbd": "Target TBD", "partial": "12 months incomplete",
}


# ------------------------------------------------------------------ periods
def parse_q(p):
    y, q = p.split("-Q")
    return int(y), int(q)


def q_index(p):
    y, q = parse_q(p)
    return y * 4 + q - 1


def q_from_index(i):
    return f"{i // 4}-Q{i % 4 + 1}"


def q_end(p):
    y, q = parse_q(p)
    m = q * 3
    nxt = dt.date(y + (m // 12), (m % 12) + 1, 1)
    return nxt - dt.timedelta(days=1)


def periods_between(a, b):
    return [q_from_index(i) for i in range(q_index(a), q_index(b) + 1)]


def date_to_q(d):
    return f"{d.year}-Q{(d.month - 1) // 3 + 1}"


# ------------------------------------------------------------------ expectation
def _clamp(x):
    return max(0.0, min(1.0, x))


def expected(B, M, T, end):
    """Time-phased value we expect by `end`: straight line from baseline at project start to the
    2027 milestone, then on to the 2030 target. With no milestone: baseline straight to 2030 target."""
    if B is None or T is None:
        return None
    if M is None:
        f = _clamp((end - START).days / (TARGET_DATE - START).days)
        return B + (T - B) * f
    if end <= MILESTONE_DATE:
        f = _clamp((end - START).days / (MILESTONE_DATE - START).days)
        return B + (M - B) * f
    f = _clamp((end - MILESTONE_DATE).days / (TARGET_DATE - MILESTONE_DATE).days)
    return M + (T - M) * f


def pick(ind, kind, landscape):
    """Baseline / milestone / target for a landscape. Split-scope indicators use the landscape's own
    number; combined-scope use the project-wide number."""
    d = ind[kind]
    if ind["scope"] == "split" and landscape in ("MAU", "TSV"):
        return d.get(landscape)
    if ind["scope"] == "split":
        return None
    return d.get("all")


# ------------------------------------------------------------------ aggregation
class Store:
    """Values for one indicator, indexed by (landscape, disagg_type, disagg_value) -> {period: value}."""

    def __init__(self, ind, rows):
        self.ind = ind
        self.s = {}
        latest_sub = {}
        for r in rows:
            k = (r["landscape"], r["disagg_type"], r["disagg_value"])
            per = r["period"]
            v = float(r["value"])
            d = self.s.setdefault(k, {})
            if ind["calc"] == "latest":
                # several partners for a level indicator: most recently submitted wins
                sub = r.get("submitted_on") or ""
                if per not in d or sub >= latest_sub.get((k, per), ""):
                    d[per] = v
                    latest_sub[(k, per)] = sub
            else:
                d[per] = d.get(per, 0.0) + v  # partners' results add up

    def landscape_value(self, ls, dtype, dval, period):
        """Return (value, n_quarters_with_data, observed_period) for one landscape at `period`, excluding baseline."""
        d = self.s.get((ls, dtype, dval))
        if not d:
            return None, 0, None
        pi = q_index(period)
        calc = self.ind["calc"]
        if calc == "sum":
            ps = [p for p in d if q_index(p) <= pi]
            return (sum(d[p] for p in ps), len(ps), period) if ps else (None, 0, None)
        if calc == "rolling12":
            ps = [p for p in d if pi - 3 <= q_index(p) <= pi]
            return (sum(d[p] for p in ps), len(ps), period) if ps else (None, 0, None)
        ps = [p for p in d if q_index(p) <= pi]
        if not ps:
            return None, 0, None
        last = max(ps, key=q_index)
        return d[last], 1, last   # a level is judged at the quarter it was measured

    def value(self, landscape, dtype, dval, period):
        """Aggregate for 'ALL' (project-wide) or a single landscape. Returns (value, n_quarters)."""
        ind = self.ind
        if landscape != "ALL":
            return self.landscape_value(landscape, dtype, dval, period)
        parts = [self.landscape_value(ls, dtype, dval, period) for ls in ind["landscapes"]]
        parts = [p for p in parts if p[0] is not None]
        if not parts:
            return None, 0, None
        nq = min(p[1] for p in parts)
        obs = max((p[2] for p in parts), key=q_index)
        if ind["calc"] == "latest":
            return sum(p[0] for p in parts) / len(parts), nq, obs   # simple mean of landscape levels
        return sum(p[0] for p in parts), nq, obs


def assess(ind, landscape, dtype, V, nq, period):
    """Status of value V against the time-phased expectation. Only the total (dtype 'total') is assessed."""
    out = dict(value=V, baseline=None, expected=None, milestone=None, target=None, pct_of_target=None, ratio=None, status=None)
    B = pick(ind, "baseline", landscape)
    M = pick(ind, "milestone", landscape)
    T = pick(ind, "target", landscape)
    if ind["scope"] == "combined" and landscape != "ALL" and len(ind["landscapes"]) > 1:
        return out   # one project-wide target: judged at project level only
    if ind["scope"] == "split" and landscape == "ALL":
        return out   # separate Mau / Tsavo targets: judged per landscape, never as a blended number
    if ind["calc"] == "sum" and B is None:
        B = 0.0
    if ind["calc"] == "sum" and landscape == "ALL":
        V = V + (B or 0.0) if (V is not None and dtype == "total") else V
    out.update(value=V, baseline=B, milestone=M, target=T)
    if dtype != "total":
        return out
    if V is None:
        out["status"] = "no_data"
        return out
    if ind["calc"] == "rolling12" and nq < 4:
        out["status"] = "partial"
        return out
    if B is None:
        out["status"] = "baseline_tbd"
        return out
    if T is None and M is None:
        out["status"] = "target_tbd"
        return out
    tgt = T if T is not None else M
    out["pct_of_target"] = (V - B) / (tgt - B) if tgt != B else None
    exp = expected(B, M, tgt if T is None else T, q_end(period))
    out["expected"] = exp
    met = V >= tgt if ind["direction"] == "up" else V <= tgt
    if met and (T is not None):
        out["status"] = "target_met"
        out["ratio"] = None
        return out
    if exp is None or exp == B:
        out["status"] = "on_track" if (V - B) * (1 if ind["direction"] == "up" else -1) >= 0 else "off_track"
        return out
    ratio = (V - B) / (exp - B)
    out["ratio"] = ratio
    out["status"] = "on_track" if ratio >= ON_TRACK else "watch" if ratio >= WATCH else "off_track"
    return out
