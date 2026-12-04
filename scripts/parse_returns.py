#!/usr/bin/env python3
"""Reads partner quarterly return workbooks from data/inbox/ and writes data/csv/values_returns.csv
(plus data/csv/return_issues.csv listing anything that failed a check).

  python scripts/parse_returns.py

Layout read (must match scripts/build_template.py):
  'Quarterly Return'  B3 partner, B4 period, B5 prepared by, B6 date; table header on row 8, data from row 9
  columns A code, E landscape, F total, G female, H male, I youth, J source document, K reference, L notes
"""
import csv
import datetime as dt
import glob
import os
import re

import openpyxl

from hih import INDS, ROOT

LAND = {"Mau": "MAU", "Tsavo": "TSV", "SOK-wide": "SOK"}
COLS = ["period", "indicator_code", "landscape", "disagg_type", "disagg_value", "value", "partner", "source",
        "source_document", "reference", "submitted_on", "is_demo"]


def num(x):
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def parse_file(path):
    rows, issues = [], []
    name = os.path.basename(path)
    wb = openpyxl.load_workbook(path, data_only=True)
    if "Quarterly Return" not in wb.sheetnames:
        return rows, [(name, "", "", "No 'Quarterly Return' sheet. Was the sheet renamed?")]
    ws = wb["Quarterly Return"]
    partner, period, submitted = ws["B3"].value, ws["B4"].value, ws["B6"].value
    if not period or not re.fullmatch(r"20\d\d-Q[1-4]", str(period)):
        return rows, [(name, "", "", "Reporting period (cell B4) is missing or not like 2026-Q3")]
    if isinstance(submitted, (dt.datetime, dt.date)):
        submitted = submitted.date().isoformat() if isinstance(submitted, dt.datetime) else submitted.isoformat()
    else:
        submitted = dt.date.fromtimestamp(os.path.getmtime(path)).isoformat()
    n_formula_blank = 0
    for r in range(9, ws.max_row + 1):
        code = ws.cell(r, 1).value
        if code not in INDS:
            continue
        ind = INDS[code]
        ls = LAND.get(ws.cell(r, 5).value)
        total, fem, male, youth = (num(ws.cell(r, c).value) for c in (6, 7, 8, 9))
        src, ref = ws.cell(r, 10).value or "", ws.cell(r, 11).value or ""
        chk = ws.cell(r, 13).value
        if total is None:
            if ind["people"] and ind["calc"] == "sum":
                n_formula_blank += 1
            continue
        if ls is None:
            issues.append((name, period, code, "Unknown landscape"))
            continue
        if chk not in (None, "", "OK"):
            issues.append((name, period, f"{code} {ws.cell(r, 5).value}", f"Check column says: {chk}"))
            continue
        if total < 0 and code != "SO2-4":
            issues.append((name, period, f"{code} {ws.cell(r, 5).value}", "Negative value"))
            continue
        base = dict(period=period, indicator_code=code, landscape=ls, partner=partner, source="quarterly_return",
                    source_document=src, reference=ref, submitted_on=submitted, is_demo="N")
        rows.append({**base, "disagg_type": "total", "disagg_value": "All", "value": total})
        if ind["people"]:
            if fem is not None:
                rows.append({**base, "disagg_type": "sex", "disagg_value": "Female", "value": fem})
            if male is not None and ind["calc"] == "sum":
                rows.append({**base, "disagg_type": "sex", "disagg_value": "Male", "value": male})
            if youth is not None:
                rows.append({**base, "disagg_type": "youth", "disagg_value": "Youth", "value": youth})
    return rows, issues


def main():
    all_rows, all_issues = [], []
    files = sorted(f for f in glob.glob(os.path.join(ROOT, "data", "inbox", "*.xlsx")) if not os.path.basename(f).startswith("~$"))
    for f in files:
        r, i = parse_file(f)
        all_rows += r
        all_issues += i
        print(f"{os.path.basename(f)}: {len(r)} values, {len(i)} issues")
    os.makedirs(os.path.join(ROOT, "data", "csv"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "csv", "values_returns.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(all_rows)
    with open(os.path.join(ROOT, "data", "csv", "return_issues.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "period", "row", "issue"])
        w.writerows(all_issues)
    print(f"{len(files)} file(s), {len(all_rows)} values, {len(all_issues)} issue(s)")


if __name__ == "__main__":
    main()
