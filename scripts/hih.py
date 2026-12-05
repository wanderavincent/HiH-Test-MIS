"""Shared logic for the HiH MIS: project quarters, planned path and status.

Project years start on 1 April (Y1 = Apr 2025 - Mar 2026). A period id looks like 'Y2-Q2'
(Jul-Sep 2026). The MIS page and the Power BI CSVs both use the numbers worked out here.
"""
import datetime as dt
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = json.load(open(os.path.join(ROOT, "config", "registry.json"), encoding="utf-8"))
CFG = REG["config"]

START = dt.date.fromisoformat(CFG["start_date"])
D2026 = dt.date.fromisoformat(CFG.get("target2026_date", "2026-12-31"))
MILESTONE_DATE = dt.date.fromisoformat(CFG["milestone_date"])
TARGET_DATE = dt.date.fromisoformat(CFG["target_date"])
ON_TRACK = CFG["status_rules"]["on_track"]
AT_RISK = CFG["status_rules"].get("at_risk", CFG["status_rules"].get("watch", 0.6))

STATUS_LABEL = {
    "on_track": "On track", "at_risk": "At risk", "off_track": "Off track", "target_met": "Target met",
    "no_data": "No data yet", "baseline_only": "Baseline only", "baseline_tbd": "Baseline TBD",
    "target_tbd": "Target TBD", "partial": "12 months incomplete", "project_level": "Judged project-wide",
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ------------------------------------------------------------------ periods
def p_index(pid):
    y, q = re.fullmatch(r"Y(\d+)-Q([1-4])", pid).groups()
    return (int(y) - 1) * 4 + int(q) - 1


def p_from_index(i):
    return f"Y{i // 4 + 1}-Q{i % 4 + 1}"


def p_start(pid):
    i = p_index(pid)
    m = START.month - 1 + 3 * i
    return dt.date(START.year + m // 12, m % 12 + 1, 1)


def p_end(pid):
    return p_start(p_from_index(p_index(pid) + 1)) - dt.timedelta(days=1)


def p_label(pid, short=False):
    s, e = p_start(pid), p_end(pid)
    y, q = pid.split("-")
    if short:
        return f"{y} {q}"
    yr = f"{s.year}" if s.year == e.year else f"{s.year}/{str(e.year)[2:]}"
    return f"{y} {q} ({MONTHS[s.month - 1]}–{MONTHS[e.month - 1]} {yr})"


def date_to_p(d):
    months = (d.year - START.year) * 12 + d.month - START.month
    return p_from_index(max(0, months // 3))


def parse_period(text):
    """'Y2 Q1 (Apr–Jun 2026)', 'Y2-Q1', 'Jul 2026', 'Y1 (2025-26)' or a date -> period id."""
    if text is None or text == "":
        return None
    if isinstance(text, dt.datetime):
        return date_to_p(text.date())
    if isinstance(text, dt.date):
        return date_to_p(text)
    t = str(text).strip()
    m = re.match(r"Y(\d)\s*[- ]?\s*Q([1-4])", t)
    if m:
        return f"Y{m.group(1)}-Q{m.group(2)}"
    m = re.match(r"([A-Za-z]{3})[a-z]*\s+(\d{4})", t)
    if m and m.group(1).title() in MONTHS:
        return date_to_p(dt.date(int(m.group(2)), MONTHS.index(m.group(1).title()) + 1, 1))
    m = re.match(r"Y(\d)\b", t)
    if m:
        return f"Y{m.group(1)}-Q4"   # a whole project year: counted at its last quarter
    return None


def periods_between(a, b):
    return [p_from_index(i) for i in range(p_index(a), p_index(b) + 1)]


# ------------------------------------------------------------------ planned path
def pick(ind, kind, landscape):
    """Number for a landscape. 'split' indicators have their own Mau / Tsavo numbers."""
    d = ind.get(kind) or {}
    if ind["scope"] == "split":
        return d.get(landscape) if landscape in ("MAU", "TSV") else None
    return d.get("all")


def plan_points(ind, landscape):
    B = pick(ind, "baseline", landscape)
    if B is None and ind["calc"] == "sum":
        B = 0.0
    if B is None:
        return None
    pts = [(START, B)]
    up = ind["direction"] == "up"
    for kind, d in (("target2026", D2026), ("milestone", MILESTONE_DATE), ("target", TARGET_DATE)):
        v = pick(ind, kind, landscape)
        if v is None:
            continue
        if (up and v < pts[-1][1]) or (not up and v > pts[-1][1]):
            continue   # e.g. a 2026 target written as 'new' items below the baseline: ignore
        pts.append((d, v))
    return pts if len(pts) > 1 else None


def plan_value(pts, when):
    if not pts:
        return None
    if when <= pts[0][0]:
        return pts[0][1]
    for (d0, v0), (d1, v1) in zip(pts, pts[1:]):
        if when <= d1:
            return v0 + (v1 - v0) * (when - d0).days / (d1 - d0).days
    return pts[-1][1]


def assess(ind, landscape, value, n_quarters, period, observed_period=None):
    """Status of `value` (already including the baseline for counts) against the planned path."""
    out = dict(expected=None, baseline=None, milestone=None, target=None, target2026=None,
               pct_of_target=None, ratio=None, status=None)
    if ind["scope"] == "combined" and landscape in ("MAU", "TSV"):
        out["status"] = "project_level"
        return out
    if ind["scope"] == "split" and landscape == "ALL":
        out["status"] = "project_level"   # judged per landscape
        return out
    B = pick(ind, "baseline", landscape)
    if B is None and ind["calc"] == "sum":
        B = 0.0
    T, M, T26 = pick(ind, "target", landscape), pick(ind, "milestone", landscape), pick(ind, "target2026", landscape)
    out.update(baseline=B, milestone=M, target=T, target2026=T26)
    if value is None:
        out["status"] = "no_data"
        return out
    if ind["calc"] == "rolling12" and n_quarters < 4:
        out["status"] = "partial"
        return out
    if B is None:
        out["status"] = "baseline_tbd"
        return out
    if ind["calc"] == "latest" and abs(value - B) < 1e-9:
        out["status"] = "baseline_only"   # no new measurement since the baseline
        return out
    pts = plan_points(ind, landscape)
    if not pts:
        out["status"] = "baseline_only" if value == B else "target_tbd"
        return out
    final = pts[-1][1]
    if final != B:
        out["pct_of_target"] = (value - B) / (final - B)
    exp = plan_value(pts, p_end(observed_period or period))
    out["expected"] = exp
    up = ind["direction"] == "up"
    if T is not None and ((up and value >= T) or (not up and value <= T)):
        out["status"] = "target_met"
        return out
    if exp is None or exp == B:
        out["status"] = "on_track" if (value - B) * (1 if up else -1) >= 0 else "off_track"
        return out
    ratio = (value - B) / (exp - B)
    out["ratio"] = ratio
    out["status"] = "on_track" if ratio >= ON_TRACK else "at_risk" if ratio >= AT_RISK else "off_track"
    return out


# ------------------------------------------------------------------ text helpers
def to_number(x):
    """Plain numbers only: 13, '1,000', '≥300', '<5%', '53%'. Anything with words -> None."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    t = str(x).strip().replace("≥", "").replace("≤", "").lstrip("<>~ ").rstrip("% ")
    if re.fullmatch(r"-?\d[\d,]*\.?\d*", t):
        return float(t.replace(",", ""))
    return None


def landscape_numbers(text):
    """'MAU: 41% / TSV: 20%' or 'MAU: 0.79 / TSV: 0.48' -> {'MAU': 41.0, 'TSV': 20.0}."""
    out = {}
    if not text:
        return out
    for key, ls in (("MAU", "MAU"), ("Mau", "MAU"), ("TSV", "TSV"), ("Tsavo", "TSV")):
        m = re.search(key + r"\s*[:=]\s*(-?\d[\d,]*\.?\d*)", str(text))
        if m and ls not in out:
            out[ls] = float(m.group(1).replace(",", ""))
    return out


def level_text(text):
    """Read a level value from database text.
    'MAU: 41% / TSV: 20%' -> {'MAU': 41, 'TSV': 20}; 'TSV: 26% / MAU: n/r' -> {'TSV': 26, 'not_reported': ['MAU']};
    'F 27% / Y 29% / IP 0%' -> {'ALL': 27, 'women': 27, 'youth': 29, 'ip': 0}; '53% (2023)' -> {'ALL': 53, 'year': '2023'}."""
    out = {}
    if text is None or text == "":
        return out
    if isinstance(text, (int, float)):
        return {"ALL": float(text)}
    t = str(text)
    out.update(landscape_numbers(t))
    nr = [ls for key, ls in (("MAU", "MAU"), ("Mau", "MAU"), ("TSV", "TSV"), ("Tsavo", "TSV"))
          if re.search(key + r"\s*[:=]\s*(n/?r|not reported|tbd|–|-)\b", t, re.I)]
    if nr:
        out["not_reported"] = sorted(set(nr))
    for key, name in (("F", "women"), ("Y", "youth"), ("IP", "ip")):
        m = re.search(r"(?<![A-Za-z])" + key + r"\s*[:=]?\s*(\d+\.?\d*)\s*%", t)
        if m:
            out[name] = float(m.group(1))
    if "women" in out and "MAU" not in out and "TSV" not in out:
        out["ALL"] = out["women"]
    if not any(k in out for k in ("MAU", "TSV", "ALL")):
        m = re.match(r"\s*(-?\d[\d,]*\.?\d*)\s*%?\s*(?:\((\d{4})\))?\s*$", t)
        if m:
            out["ALL"] = float(m.group(1).replace(",", ""))
            if m.group(2):
                out["year"] = m.group(2)
    return out
