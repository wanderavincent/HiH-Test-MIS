#!/usr/bin/env python3
"""Merges all value sources, computes progress and status, and writes everything the MIS and Power BI read.

  python scripts/build_data.py

Reads   data/csv/values_returns.csv   (partner quarterly returns, from parse_returns.py)
        data/csv/values_kobo.csv      (Kobo submissions, from fetch_kobo.py)   [optional]
        data/demo/values_demo.csv     (invented demo data)                     [used only if settings.include_demo]
Writes  data/mis.json                 (MIS page)
        data/csv/values.csv, progress.csv, reporting_status.csv, indicators.csv, periods.csv
"""
import csv
import datetime as dt
import json
import os

from hih import CFG, INDS, REG, ROOT, STATUS_LABEL, Store, assess, date_to_q, periods_between, q_end, q_index

SETTINGS_PATH = os.path.join(ROOT, "config", "settings.json")
DEFAULT_SETTINGS = {"include_demo": True,
                    "note": "Set include_demo to false once real partner data is in. Demo rows are always flagged is_demo=Y."}


def read_csv(path):
    if not os.path.exists(path):
        return []
    return list(csv.DictReader(open(path, encoding="utf-8")))


def main():
    if not os.path.exists(SETTINGS_PATH):
        json.dump(DEFAULT_SETTINGS, open(SETTINGS_PATH, "w"), indent=1)
    settings = json.load(open(SETTINGS_PATH))
    real = read_csv(os.path.join(ROOT, "data", "csv", "values_returns.csv")) + \
        read_csv(os.path.join(ROOT, "data", "csv", "values_kobo.csv"))
    demo = read_csv(os.path.join(ROOT, "data", "demo", "values_demo.csv")) if settings.get("include_demo") else []
    values = real + demo
    values = [v for v in values if v["indicator_code"] in INDS]
    if not values:
        raise SystemExit("No values found. Run generate_demo.py or put partner returns in data/inbox/ first.")

    latest = max((v["period"] for v in values), key=q_index)
    first = CFG["start_date"]
    start_q = f"{first[:4]}-Q{(int(first[5:7]) - 1) // 3 + 1}"
    periods = periods_between(start_q, latest)

    by_ind = {}
    for v in values:
        by_ind.setdefault(v["indicator_code"], []).append(v)

    # ---------------------------------------------------------------- progress
    progress = []
    for code, ind in INDS.items():
        store = Store(ind, by_ind.get(code, []))
        segs = [("total", "All")]
        if ind["people"]:
            segs += [("sex", "Female"), ("sex", "Male"), ("youth", "Youth")] if ind["calc"] == "sum" else \
                [("sex", "Female"), ("youth", "Youth")]
        scopes = ["ALL"] + (ind["landscapes"] if len(ind["landscapes"]) > 1 else [])
        for ls in scopes:
            for dtype, dval in segs:
                for p in periods:
                    V, nq, obs = store.value(ls, dtype, dval, p)
                    if V is None:
                        continue
                    a = assess(ind, ls, dtype, V, nq, obs)
                    progress.append({
                        "indicator_code": code, "period": p, "landscape": ls, "disagg_type": dtype, "disagg_value": dval,
                        "value": round(a["value"], 4), "baseline": a["baseline"], "expected": None if a["expected"] is None else round(a["expected"], 4),
                        "milestone_2027": a["milestone"], "target_2030": a["target"],
                        "pct_of_target": None if a["pct_of_target"] is None else round(a["pct_of_target"], 4),
                        "ratio_to_expected": None if a["ratio"] is None else round(a["ratio"], 4),
                        "obs_period": obs, "status": a["status"] or "", "status_label": STATUS_LABEL.get(a["status"], ""),
                    })
    # indicators with no data at all still get a 'no_data' row at the latest period
    have = {(r["indicator_code"]) for r in progress if r["disagg_type"] == "total"}
    for code, ind in INDS.items():
        if code not in have:
            progress.append({"indicator_code": code, "period": latest, "landscape": "ALL", "disagg_type": "total",
                             "disagg_value": "All", "value": None, "baseline": None, "expected": None,
                             "milestone_2027": None, "target_2030": None, "pct_of_target": None, "ratio_to_expected": None,
                             "obs_period": None, "status": "no_data", "status_label": STATUS_LABEL["no_data"]})

    # ---------------------------------------------------------------- reporting status (partner x quarter)
    partners = CFG["partners"]
    rep = []
    sub_dates = {}
    got = {}
    for v in values:
        if v["disagg_type"] != "total":
            continue
        k = (v["partner"], v["period"])
        got.setdefault(k, set()).add((v["indicator_code"], v["landscape"]))
        sub_dates[k] = max(sub_dates.get(k, ""), v.get("submitted_on") or "")
    for p in partners:
        rows_expected = [(i["code"], ls) for i in INDS.values() if p in i["partners"] and i["periodicity"] == "quarterly"
                         for ls in i["landscapes"]]
        for q in periods:
            if q_index(q) < q_index(start_q):
                continue
            if q_end(q) > dt.date.today() and q != latest:
                continue   # quarter not finished
            g = got.get((p, q), set())
            n_exp = len(rows_expected)
            n_got = len([r for r in rows_expected if r in g])
            rep.append({"partner": p, "period": q, "status": "Submitted" if g else "Not submitted",
                        "submitted_on": sub_dates.get((p, q), ""), "rows_expected": n_exp, "rows_reported": n_got,
                        "completeness": round(n_got / n_exp, 3) if n_exp else None})

    # ---------------------------------------------------------------- write CSVs
    csv_dir = os.path.join(ROOT, "data", "csv")
    os.makedirs(csv_dir, exist_ok=True)

    def write(name, rows, cols):
        with open(os.path.join(csv_dir, name), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    vcols = ["period", "indicator_code", "landscape", "disagg_type", "disagg_value", "value", "partner", "source",
             "source_document", "reference", "submitted_on", "is_demo"]
    write("values.csv", values, vcols)
    write("progress.csv", progress, list(progress[0].keys()))
    write("reporting_status.csv", rep, list(rep[0].keys()))
    pr = [{"period": q, "period_start": dt.date(int(q[:4]), (int(q[-1]) - 1) * 3 + 1, 1).isoformat(),
           "period_end": q_end(q).isoformat(), "year": int(q[:4]), "quarter": int(q[-1])} for q in periods]
    write("periods.csv", pr, list(pr[0].keys()))

    # ---------------------------------------------------------------- mis.json
    n_demo = sum(1 for v in values if v.get("is_demo") == "Y")
    mis = {
        "meta": {
            "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "latest_period": latest, "periods": periods,
            "is_demo": n_demo > 0, "demo_share": round(n_demo / len(values), 3),
            "n_values": len(values),
            "sources": sorted({v["source"] for v in values}),
            "project": CFG["project"], "youth_definition": CFG["youth_definition"],
            "start_date": CFG["start_date"], "milestone_date": CFG["milestone_date"], "target_date": CFG["target_date"],
            "status_rules": CFG["status_rules"], "status_labels": STATUS_LABEL,
        },
        "indicators": REG["indicators"],
        "partners": partners,
        "reporting": rep,
        "progress": [[r["indicator_code"], r["period"], r["landscape"], r["disagg_type"], r["disagg_value"], r["value"],
                      r["expected"], r["pct_of_target"], r["status"], r["baseline"], r["milestone_2027"], r["target_2030"], r.get("obs_period")]
                     for r in progress],
        "progress_cols": ["code", "period", "landscape", "dtype", "dval", "value", "expected", "pct_of_target", "status",
                          "baseline", "milestone", "target", "obs"],
        "submissions": [{"partner": k[0], "period": k[1], "submitted_on": sub_dates[k]} for k in sorted(sub_dates)],
        "values": [[v["period"], v["indicator_code"], v["landscape"], v["disagg_type"], v["disagg_value"], float(v["value"]),
                    v["partner"], v["source_document"], v.get("submitted_on", "")] for v in values],
    }
    json.dump(mis, open(os.path.join(ROOT, "data", "mis.json"), "w", encoding="utf-8"), separators=(",", ":"))
    print(f"latest period {latest}; {len(values)} values ({n_demo} demo); {len(progress)} progress rows; "
          f"{len(rep)} reporting rows; mis.json {os.path.getsize(os.path.join(ROOT, 'data', 'mis.json')) // 1024} KB")


if __name__ == "__main__":
    main()
