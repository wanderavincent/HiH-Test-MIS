#!/usr/bin/env python3
"""Builds the MIS data from the HiH project database and the quarterly trackers.

  python scripts/build_mis.py              # uses config/sources.json
  python scripts/build_mis.py --demo       # demo data only (public demo site)

config/sources.json (paths are relative to the MIS folder; * picks the newest matching file):
  {"database": "../Database/HiH_Project_Database_*.xlsx",
   "trackers": ["../Quarterly Tracker/*.xlsx"],
   "include_demo": false}

What it reads
  Database  'Indicator Summary'  wording of baselines/targets, verified cumulative value, MEL status and notes
            activity sheets       record counts, partner-verified share and MoV links (data-quality view)
  Trackers  'Quarterly Entry'    one row per activity/result: value, women, men, youth, IP, MoV  (also reads
                                  an old 'Monthly Entry' sheet and maps months to quarters)
            'Indicators'         Year 1 values, 2026 targets, type, frequency, means of verification
What it writes
  data/mis.js + data/mis.json (the page), data/csv/*.csv (Power BI)
"""
import argparse
import csv
import datetime as dt
import glob
import json
import os
import sys

import openpyxl

from hih import (CFG, REG, ROOT, STATUS_LABEL, assess, landscape_numbers, p_end, p_index, p_label, p_start,
                 parse_period, periods_between, to_number)

LS = {"MAU": "MAU", "TSV": "TSV", "SOK": "SOK", "MAU-MARA": "MAU", "TSAVO": "TSV", "ALL": "SOK"}
ENTRY_COLS = ["entry_id", "period", "indicator_code", "partner", "landscape", "description", "site", "start_date",
              "end_date", "value", "women", "men", "youth", "ip", "status", "mov_type", "mov_link", "remarks",
              "source", "source_file", "is_demo"]
YEAR1 = "Year 1 (opening balance)"


# ============================================================ helpers
def newest(pattern):
    hits = [p for p in glob.glob(os.path.join(ROOT, pattern)) if not os.path.basename(p).startswith("~$")]
    return max(hits, key=os.path.getmtime) if hits else None


def norm(s):
    return " ".join(str(s or "").replace("\n", " ").lower().split())


def header_map(ws, first_cell_values, max_row=8):
    """Find the header row (col A in first_cell_values) and map normalised header -> column index."""
    for r in range(1, max_row + 1):
        if norm(ws.cell(r, 1).value) in first_cell_values:
            return r, {norm(ws.cell(r, c).value): c for c in range(1, ws.max_column + 1) if ws.cell(r, c).value}
    return None, {}


def col(hm, *starts):
    for k, c in hm.items():
        if any(k.startswith(s) for s in starts):
            return c
    return None


def num(x):
    return to_number(x)


def iso(x):
    if isinstance(x, dt.datetime):
        return x.date().isoformat()
    if isinstance(x, dt.date):
        return x.isoformat()
    return str(x or "")


# ============================================================ readers
def read_database(path):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=False)
    ws = wb["Indicator Summary"]
    hr, hm = header_map(ws, {"indicator code"})
    summary, order = {}, []
    for r in range(hr + 1, ws.max_row + 1):
        code = ws.cell(r, 1).value
        if not code:
            continue
        g = lambda *s: ws.cell(r, col(hm, *s)).value if col(hm, *s) else None
        upd = g("date last updated")
        summary[str(code).strip()] = dict(
            level=g("level"), name=g("indicator description"), ecosystem=g("ecosystem"), unit=g("unit"),
            baseline_text=g("baseline"), baseline_year=g("baseline year"), milestone_text=g("2027 milestone"),
            target_text=g("2030 target"), value_text=g("cumulative value"), updated=iso(upd),
            db_status=g("status"), db_notes=g("notes"), logframe_ref=g("logframe ref"),
            target2026_text=g("2026 target"))
        order.append(str(code).strip())
    # activity sheets: records, partner-verified, MoV links
    sheets = []
    for name in wb.sheetnames:
        if name in ("How to use", "Indicator Summary", "Suggestions & Change Log"):
            continue
        s = wb[name]
        hr2, hm2 = header_map(s, {"id", "nr."})
        if not hr2:
            continue
        c_part, c_ver, c_mov = col(hm2, "implementer", "lead partner"), col(hm2, "partner verified"), col(hm2, "link to mov")
        c_ind, c_eco = col(hm2, "resp. indicator"), col(hm2, "ecosystem")
        for r in range(hr2 + 1, s.max_row + 1):
            if not s.cell(r, 1).value or not (c_part and s.cell(r, c_part).value):
                continue
            remarks = norm(s.cell(r, col(hm2, "remarks")).value) if col(hm2, "remarks") else ""
            sheets.append(dict(sheet=name, partner=s.cell(r, c_part).value,
                               landscape=LS.get(str(s.cell(r, c_eco).value or "").upper(), "SOK") if c_eco else "SOK",
                               indicator=s.cell(r, c_ind).value if c_ind else "",
                               verified=str(s.cell(r, c_ver).value or "").strip().upper() == "Y" if c_ver else False,
                               has_mov=bool(s.cell(r, c_mov).value) if c_mov else False,
                               superseded="superseded" in remarks))
    return summary, order, sheets


def read_tracker(path):
    wb = openpyxl.load_workbook(path, data_only=True)
    sheet = "Quarterly Entry" if "Quarterly Entry" in wb.sheetnames else "Monthly Entry" if "Monthly Entry" in wb.sheetnames else None
    entries, ind_info = [], {}
    if sheet:
        ws = wb[sheet]
        hr, hm = header_map(ws, {"#"})
        g = lambda r, *s: ws.cell(r, col(hm, *s)).value if col(hm, *s) else None
        for r in range(hr + 1, ws.max_row + 1):
            code, partner = g(r, "indicator code"), g(r, "partner")
            if not code or not partner:
                continue
            eco = str(g(r, "ecosystem") or "").strip().upper()
            entries.append(dict(
                period=parse_period(g(r, "reporting quarter", "reporting month")), indicator_code=str(code).strip(),
                partner=str(partner).strip(), landscape=LS.get(eco, "SOK"), description=g(r, "activity"),
                site=g(r, "site"), start_date=iso(g(r, "start date")), end_date=iso(g(r, "end date")),
                value=num(g(r, "value")), women=num(g(r, "women")), men=num(g(r, "men")), youth=num(g(r, "youth")),
                ip=num(g(r, "ip")), status=g(r, "status") or "", mov_type=g(r, "mov type") or "",
                mov_link=g(r, "link to mov") or "", remarks=g(r, "remarks") or "", source="quarterly tracker",
                source_file=os.path.basename(path), is_demo="N"))
    if "Indicators" in wb.sheetnames:
        ws = wb["Indicators"]
        hr, hm = header_map(ws, {"code"}, 3)
        for r in range(hr + 1, ws.max_row + 1):
            code = ws.cell(r, 1).value
            if not code:
                continue
            g = lambda *s: ws.cell(r, col(hm, *s)).value if col(hm, *s) else None
            ind_info[str(code).strip()] = dict(full_name=g("full indicator"), mov=g("means of verification"),
                                               frequency=g("frequency"), type=g("type"), db_sheet=g("database sheet"),
                                               y1=num(g("value to 31 mar 2026")), target2026=num(g("2026 target")),
                                               logframe_ref=g("logframe ref"))
    return entries, ind_info


# ============================================================ checks
def entry_checks(e, known):
    out = []
    v, w, m, y, ip = e["value"], e["women"], e["men"], e["youth"], e["ip"]
    if e["indicator_code"] not in known and e["indicator_code"] != "OTHER":
        out.append("Unknown indicator code")
    if not e["period"]:
        out.append("Reporting quarter missing")
    if v is not None and w is not None and m is not None and abs(w + m - v) > 1e-9:
        out.append("Women + men differ from value")
    if v is not None and y is not None and y > v:
        out.append("Youth more than value")
    if v is not None and ip is not None and ip > v:
        out.append("IP more than value")
    if str(e["status"]).lower() == "completed" and not e["mov_link"]:
        out.append("MoV link missing")
    if v is None and str(e["status"]).lower() == "completed" and e["indicator_code"] != "OTHER":
        out.append("Completed but no value")
    return out


# ============================================================ main build
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    src_cfg = json.load(open(os.path.join(ROOT, "config", "sources.json"), encoding="utf-8"))
    db_path = None if a.demo else (newest(src_cfg["database"]) if src_cfg.get("database") else None)
    tr_paths = [] if a.demo else sorted({p for pat in src_cfg.get("trackers", []) for p in glob.glob(os.path.join(ROOT, pat))
                                         if not os.path.basename(p).startswith("~$")})
    include_demo = a.demo or src_cfg.get("include_demo", False)

    # ---------------------------------------------------------------- registry (+ database wording)
    inds = {i["code"]: dict(i) for i in REG["indicators"]}
    summary, order, db_sheets = ({}, [], [])
    if db_path:
        summary, order, db_sheets = read_database(db_path)
        print(f"database: {os.path.relpath(db_path, ROOT)} ({len(summary)} indicators, {len(db_sheets)} records)")
    entries, info = [], {}
    for p in tr_paths:
        e, i = read_tracker(p)
        entries += e
        for k, v in i.items():
            info.setdefault(k, v)
        print(f"tracker:  {os.path.relpath(p, ROOT)} ({len(e)} entries)")
    if not db_path and not tr_paths and not include_demo:
        sys.exit("No database or tracker found. Check config/sources.json.")
    for code, ind in inds.items():
        s, t = summary.get(code, {}), info.get(code, {})
        for k in ("baseline_text", "milestone_text", "target_text", "value_text", "db_status", "db_notes", "updated",
                  "baseline_year"):
            ind[k] = s.get(k)
        if s.get("name"):
            ind["name"] = s["name"]
        if s.get("level"):
            ind["level"] = s["level"]
        ind["logframe_ref"] = s.get("logframe_ref") or t.get("logframe_ref")
        ind["full_name"] = t.get("full_name")
        ind["mov"] = t.get("mov")
        ind["frequency"] = t.get("frequency") or ind.get("periodicity")
        ind["db_sheet"] = t.get("db_sheet")
        t26 = t.get("target2026") if t.get("target2026") is not None else to_number(s.get("target2026_text"))
        ind["target2026"] = {"all": t26 if ind["scope"] != "split" else None, "MAU": None, "TSV": None}
        ind["y1"] = t.get("y1")
    codes = [c for c in order if c in inds] + [c for c in inds if c not in order]

    # ---------------------------------------------------------------- entries (+ Year 1 opening balances, demo)
    for code in codes:
        y1 = inds[code].get("y1")
        if y1 and inds[code]["calc"] != "latest":
            entries.append(dict(period="Y1-Q4", indicator_code=code, partner=YEAR1, landscape="SOK",
                                description="Year 1 total (Apr 2025 – Mar 2026) from the Year 1 report", site="",
                                start_date="2025-04-01", end_date="2026-03-31", value=y1, women=None, men=None,
                                youth=None, ip=None, status="Completed", mov_type="Year 1 report", mov_link="Year 1 report",
                                remarks="", source="Year 1 report", source_file="", is_demo="N"))
    extra = [os.path.join(ROOT, "data", "source", "kobo_entries.csv")]
    if include_demo:
        extra.append(os.path.join(ROOT, "data", "demo", "entries_demo.csv"))
    for dpath in extra:
        if not os.path.exists(dpath):
            continue
        for r in csv.DictReader(open(dpath, encoding="utf-8")):
            for k in ("value", "women", "men", "youth", "ip"):
                r[k] = num(r[k]) if r[k] != "" else None
            entries.append(r)
    seen, uniq = set(), []
    for e in entries:   # same row in two tracker files (partner copy + consolidated copy) counts once
        key = (e["partner"], e["period"], e["indicator_code"], norm(e["description"]), e["value"], norm(e["site"]))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(e)
    entries = uniq
    for k, e in enumerate(entries, 1):
        e["entry_id"] = k
        e["checks"] = entry_checks(e, inds)
    dated = [e for e in entries if e["period"]]
    if not dated:
        sys.exit("No entries with a reporting quarter.")
    latest = max((e["period"] for e in dated if e["source"] != "Year 1 report"), key=p_index, default="Y1-Q4")
    periods = periods_between("Y1-Q1", latest)

    # ---------------------------------------------------------------- progress
    agg = {}   # (code, period, ls) -> dict
    for e in dated:
        if e["indicator_code"] not in inds:
            continue
        for ls in ("ALL", e["landscape"]) if e["landscape"] in ("MAU", "TSV") else ("ALL",):
            a_ = agg.setdefault((e["indicator_code"], e["period"], ls),
                                dict(v=0.0, nv=0, w=0.0, m=0.0, y=0.0, ip=0.0, cov=0.0, ycov=0.0, vals=[]))
            if e["value"] is not None:
                a_["v"] += e["value"]
                a_["nv"] += 1
                a_["vals"].append(e["value"])
                if e["women"] is not None and e["men"] is not None:
                    a_["w"] += e["women"]
                    a_["m"] += e["men"]
                    a_["cov"] += e["value"]
                if e["youth"] is not None:
                    a_["y"] += e["youth"]
                    a_["ycov"] += e["value"]
                if e["ip"] is not None:
                    a_["ip"] += e["ip"]
    latest_db_period = latest
    progress = []
    for code in codes:
        ind = inds[code]
        db_levels = landscape_numbers(ind.get("value_text")) if ind["calc"] == "latest" else {}
        db_total = to_number(ind.get("value_text")) if ind["calc"] != "latest" else None
        for ls in ("ALL", "MAU", "TSV"):
            for p in periods:
                pi = p_index(p)
                rows = [(q, agg.get((code, q, ls))) for q in periods if agg.get((code, q, ls)) and agg[(code, q, ls)]["nv"]]
                if ind["calc"] == "sum":
                    sel = [r for q, r in rows if p_index(q) <= pi]
                elif ind["calc"] == "rolling12":
                    sel = [r for q, r in rows if pi - 3 <= p_index(q) <= pi]
                else:
                    sel = [r for q, r in rows if p_index(q) <= pi][-1:]
                obs = None
                if ind["calc"] == "latest":
                    lst = [q for q, r in rows if p_index(q) <= pi]
                    obs = lst[-1] if lst else None
                    val = (sum(sel[0]["vals"]) / len(sel[0]["vals"])) if sel else None
                    # database text such as 'MAU: 41% / TSV: 20%' is the latest verified level
                    if ls in db_levels and p == latest_db_period and val is None:
                        val, obs = db_levels[ls], latest_db_period
                    if ls == "ALL" and ind["scope"] != "split" and val is None and db_levels and p == latest_db_period:
                        val, obs = sum(db_levels.values()) / len(db_levels), latest_db_period
                else:
                    val = sum(r["v"] for r in sel) if sel else None
                if val is None and not (ind["calc"] != "latest" and ls == "ALL" and p == latest and db_total is not None):
                    continue
                W = sum(r["w"] for r in sel) if ind["calc"] != "latest" else None
                M = sum(r["m"] for r in sel) if ind["calc"] != "latest" else None
                Y = sum(r["y"] for r in sel) if ind["calc"] != "latest" else None
                IP = sum(r["ip"] for r in sel) if ind["calc"] != "latest" else None
                cov = sum(r["cov"] for r in sel) if sel else 0
                ycov = sum(r["ycov"] for r in sel) if sel else 0
                entries_val, verified = val, False
                if ind["calc"] != "latest" and ls == "ALL" and p == latest and db_total is not None:
                    verified = True
                    val = db_total
                nq = len({q for q, r in rows if (pi - 3 <= p_index(q) <= pi)}) if ind["calc"] == "rolling12" else 4
                if ind["calc"] == "rolling12":
                    nq = 4 if pi >= 3 else pi + 1   # quarters elapsed in the window, reported or not
                a_ = assess(ind, ls, val, nq, p, obs)
                progress.append(dict(
                    indicator_code=code, period=p, landscape=ls, value=val, entries_value=entries_val,
                    verified="Y" if verified else "N", women=W if W else None, men=M if M else None,
                    youth=Y if Y else None, ip=IP if IP else None,
                    sex_coverage=round(cov / entries_val, 3) if (entries_val and ind["people"] and ind["calc"] != "latest") else None,
                    youth_coverage=round(ycov / entries_val, 3) if (entries_val and ind["people"] and ind["calc"] != "latest") else None,
                    baseline=a_["baseline"], expected=a_["expected"], target2026=a_["target2026"],
                    milestone_2027=a_["milestone"], target_2030=a_["target"], pct_of_target=a_["pct_of_target"],
                    ratio_to_expected=a_["ratio"], obs_period=obs, status=a_["status"] or "",
                    status_label=STATUS_LABEL.get(a_["status"], "")))
    have = {r["indicator_code"] for r in progress}
    for code in codes:
        if code not in have:
            a_ = assess(inds[code], "ALL" if inds[code]["scope"] != "split" else "MAU", None, 0, latest)
            progress.append(dict(indicator_code=code, period=latest, landscape="ALL", value=None, entries_value=None,
                                 verified="N", status="no_data", status_label=STATUS_LABEL["no_data"],
                                 baseline=a_["baseline"], milestone_2027=a_["milestone"], target_2030=a_["target"],
                                 target2026=a_["target2026"]))

    # ---------------------------------------------------------------- reporting by partner and quarter
    partners = CFG["partners"]
    rep_periods = [p for p in periods if any(e["period"] == p and e["source"] not in ("Year 1 report",) for e in dated)]
    first_rep = min(rep_periods, key=p_index) if rep_periods else latest
    rep_periods = periods_between(first_rep, latest)
    reporting = []
    for pt in partners:
        for p in rep_periods:
            es = [e for e in dated if e["partner"] == pt and e["period"] == p]
            n = len(es)
            reporting.append(dict(partner=pt, period=p, entries=n,
                                  indicator_entries=sum(1 for e in es if e["indicator_code"] != "OTHER"),
                                  with_value=sum(1 for e in es if e["value"] is not None),
                                  with_mov=sum(1 for e in es if e["mov_link"]),
                                  issues=sum(1 for e in es if e["checks"]),
                                  status="Reported" if n else "Nothing received"))

    # ---------------------------------------------------------------- data checks
    checks = []
    for e in entries:
        for c in e["checks"]:
            checks.append(dict(kind="Entry", partner=e["partner"], period=e["period"] or "", indicator_code=e["indicator_code"],
                               item=(e["description"] or "")[:90], issue=c))
    for code in codes:
        ind = inds[code]
        r = next((x for x in progress if x["indicator_code"] == code and x["landscape"] == "ALL" and x["period"] == latest), None)
        if r and r.get("verified") == "Y" and r.get("entries_value") is not None and abs((r["entries_value"] or 0) - (r["value"] or 0)) > 1e-6:
            checks.append(dict(kind="Reconciliation", partner="", period=latest, indicator_code=code,
                               item=f"Database {r['value']:g} vs tracker entries {r['entries_value']:g}",
                               issue="Database and tracker totals differ"))
        if r and r.get("verified") == "Y" and r.get("entries_value") is None and (r["value"] or 0) > 0:
            checks.append(dict(kind="Reconciliation", partner="", period=latest, indicator_code=code,
                               item=f"Database {r['value']:g}; no values in the tracker",
                               issue="Database value not backed by tracker entries"))
        if ind["people"] and r and r.get("sex_coverage") is not None and r["sex_coverage"] < 0.9:
            checks.append(dict(kind="Disaggregation", partner="", period=latest, indicator_code=code,
                               item=f"{round((1 - r['sex_coverage']) * 100)}% of the total has no women/men split",
                               issue="Sex disaggregation incomplete"))
    for p in partners:
        rr = next((x for x in reporting if x["partner"] == p and x["period"] == latest), None)
        if rr and rr["entries"] == 0:
            checks.append(dict(kind="Reporting", partner=p, period=latest, indicator_code="", item="",
                               issue=f"No entries for {p_label(latest)}"))
    db_stats = {}
    for r in db_sheets:
        if r["superseded"]:
            continue
        s = db_stats.setdefault(r["sheet"], dict(sheet=r["sheet"], records=0, verified=0, with_mov=0))
        s["records"] += 1
        s["verified"] += r["verified"]
        s["with_mov"] += r["has_mov"]

    # ---------------------------------------------------------------- OTHER reach
    other = [e for e in dated if e["indicator_code"] == "OTHER" and e["value"] is not None]
    reach = dict(people=sum(e["value"] for e in other), women=sum(e["women"] or 0 for e in other),
                 men=sum(e["men"] or 0 for e in other), youth=sum(e["youth"] or 0 for e in other), events=len(other))

    # ---------------------------------------------------------------- write
    csv_dir = os.path.join(ROOT, "data", "csv")
    os.makedirs(csv_dir, exist_ok=True)

    def write(name, rows, cols):
        with open(os.path.join(csv_dir, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    pcols = ["indicator_code", "period", "landscape", "value", "entries_value", "verified", "women", "men", "youth", "ip",
             "sex_coverage", "youth_coverage", "baseline", "expected", "target2026", "milestone_2027", "target_2030",
             "pct_of_target", "ratio_to_expected", "obs_period", "status", "status_label"]
    write("progress.csv", progress, pcols)
    write("entries.csv", entries, ENTRY_COLS + ["checks"])
    write("reporting.csv", reporting, list(reporting[0].keys()) if reporting else ["partner"])
    write("data_checks.csv", checks, ["kind", "partner", "period", "indicator_code", "item", "issue"])
    write("periods.csv", [dict(period=p, label=p_label(p), short=p_label(p, True), start=p_start(p).isoformat(),
                               end=p_end(p).isoformat(), sort=p_index(p)) for p in periods],
          ["period", "label", "short", "start", "end", "sort"])
    icsv = []
    for c in codes:
        i = inds[c]
        icsv.append(dict(indicator_code=c, logframe_ref=i.get("logframe_ref"), level=i["level"], indicator=i["name"],
                         unit=i["unit"], calc=i["calc"], direction=i["direction"], scope=i["scope"],
                         people="Y" if i["people"] else "N", frequency=i.get("frequency"), partners="; ".join(i["partners"]),
                         landscapes="; ".join(i["landscapes"]), baseline_text=i.get("baseline_text"),
                         milestone_text=i.get("milestone_text"), target_text=i.get("target_text"),
                         mel_status=i.get("db_status"), mel_notes=i.get("db_notes"), mov=i.get("mov")))
    write("indicators.csv", icsv, list(icsv[0].keys()))

    def r4(x):
        return None if x is None else round(x, 4)

    meta = dict(
        generated_at=dt.datetime.now().strftime("%d %b %Y %H:%M"), latest_period=latest, periods=periods,
        period_labels={p: p_label(p) for p in periods}, period_short={p: p_label(p, True) for p in periods},
        is_demo=include_demo, project=CFG["project"], youth_definition=CFG["youth_definition"],
        start_date=CFG["start_date"], milestone_date=CFG["milestone_date"], target_date=CFG["target_date"],
        status_rules={"on_track": CFG["status_rules"]["on_track"], "at_risk": CFG["status_rules"].get("at_risk", 0.6)},
        status_labels=STATUS_LABEL,
        sources=dict(database=os.path.basename(db_path) if db_path else None,
                     database_updated=max((i.get("updated") or "" for i in inds.values()), default=""),
                     trackers=[os.path.basename(p) for p in tr_paths], demo=include_demo),
        reach_other=reach)
    for i in inds.values():
        i.pop("y1", None)
    mis = dict(meta=meta, indicators=[inds[c] for c in codes], partners=partners, reporting=reporting,
               progress=[{k: (r4(v) if isinstance(v, float) else v) for k, v in r.items() if v not in (None, "")}
                         for r in progress],
               entries=[{k: e[k] for k in ENTRY_COLS + ["checks"] if e.get(k) not in (None, "", [])} for e in entries],
               checks=checks, db_sheets=list(db_stats.values()))
    txt = json.dumps(mis, ensure_ascii=False, separators=(",", ":"), default=str)
    open(os.path.join(ROOT, "data", "mis.json"), "w", encoding="utf-8").write(txt)
    open(os.path.join(ROOT, "data", "mis.js"), "w", encoding="utf-8").write("window.MIS_DATA=" + txt + ";\n")
    print(f"latest quarter {p_label(latest)}; {len(entries)} entries; {len(progress)} progress rows; "
          f"{len(checks)} data checks; {'DEMO' if include_demo else 'real data'}")


if __name__ == "__main__":
    main()
