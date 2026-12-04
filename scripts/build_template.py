#!/usr/bin/env python3
"""Builds one quarterly return workbook per partner from config/registry.json.

  python scripts/build_template.py            -> templates/HiH_Quarterly_Return_<partner>.xlsx

Sheets
  Read me          what to do, colour legend, one worked example
  Quarterly Return one row per indicator x landscape the partner is expected to report
  Events_Log       optional: one row per training/meeting from the attendance sheets;
                   the Return sheet adds these up automatically for the chosen quarter
  Lists            drop-down lists (hidden)

The cell positions below are also what scripts/parse_returns.py reads. Change both together.
"""
import json
import os
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = json.load(open(os.path.join(ROOT, "config", "registry.json"), encoding="utf-8"))
CFG, INDS = REG["config"], REG["indicators"]

FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F5C4D")
INPUT_FILL = PatternFill("solid", fgColor="FFF6CC")
CALC_FILL = PatternFill("solid", fgColor="EEF1F0")
NA_FILL = PatternFill("solid", fgColor="D9D9D9")
LEVEL_FILL = PatternFill("solid", fgColor="DCE9E4")
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
LAND = {"MAU": "Mau", "TSV": "Tsavo", "SOK": "SOK-wide"}
SOURCES = ["Narrative report", "Financial report", "Attendance sheet", "Survey or assessment report",
           "GIS / remote sensing", "Partner database", "Other"]

HEADER_ROW, FIRST_ROW = 8, 9
LOG_HEADER, LOG_FIRST, LOG_LAST = 5, 6, 505


def f(bold=False, color="000000", size=10, italic=False):
    return Font(name=FONT, bold=bold, color=color, size=size, italic=italic)


def quarters():
    return [f"{y}-Q{q}" for y in range(2025, 2031) for q in range(1, 5)]


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def build(partner):
    mine = [i for i in INDS if partner in i["partners"]]
    wb = Workbook()

    # ------------------------------------------------------------ Lists (hidden)
    ls = wb.active
    ls.title = "Lists"
    for c, (title, vals) in enumerate([("Quarter", quarters()), ("Landscape", list(LAND.values())),
                                       ("Source", SOURCES),
                                       ("LogCodes", [i["code"] for i in mine if i["people"] and i["calc"] == "sum"])], 1):
        ls.cell(1, c, title).font = f(True)
        for r, v in enumerate(vals, 2):
            ls.cell(r, c, v)
    n_q, n_l, n_s = len(quarters()), len(LAND), len(SOURCES)
    n_codes = max(1, len([i for i in mine if i["people"] and i["calc"] == "sum"]))

    # ------------------------------------------------------------ Read me
    rm = wb.create_sheet("Read me", 0)
    rm.sheet_view.showGridLines = False
    rm.column_dimensions["A"].width = 3
    rm.column_dimensions["B"].width = 30
    for col in "CDEFGH":
        rm.column_dimensions[col].width = 16
    rm["B2"] = f"Harmony in Habitat: quarterly return ({partner})"
    rm["B2"].font = f(True, "1F5C4D", 15)
    rm["B3"] = "One short return each quarter, filled from the reports you already write. No new tool needed."
    rm["B3"].font = f(italic=True, color="595959")
    steps = [
        "1.  Open the 'Quarterly Return' sheet. Choose the reporting period (cell B4) and add your name and date.",
        "2.  For each row, type what happened in the quarter into the yellow cells. Leave a row blank if nothing is "
        "to report or the data is not available yet (blank is not the same as zero).",
        "3.  'New this quarter' rows: report only the new result in that quarter. The MIS adds quarters up. "
        "'Current level' rows: report the latest value (a % or a score).",
        "4.  Tell us where each number came from (narrative report, financial report, attendance sheet) and the page or file name.",
        "5.  Training and meeting numbers: you may instead list each event on the 'Events_Log' sheet, straight from "
        "your attendance sheets. The Female, Male, Youth and Total cells for those rows then fill in by themselves.",
        "6.  Check the 'Check' column. Female + Male must equal Total, and youth cannot exceed the total.",
        "7.  Send the file to the HiH MEL lead. Do not rename the sheets or move the columns.",
    ]
    for k, s in enumerate(steps):
        c = rm.cell(5 + k, 2, s)
        c.font = f()
        c.alignment = Alignment(wrap_text=True, vertical="top")
        rm.merge_cells(start_row=5 + k, start_column=2, end_row=5 + k, end_column=8)
        rm.row_dimensions[5 + k].height = 32
    r0 = 14
    rm.cell(r0, 2, "Colour key").font = f(True)
    for k, (fill, txt) in enumerate([(INPUT_FILL, "Yellow: you type here"),
                                     (CALC_FILL, "Grey: fills in by itself (you may type over it)"),
                                     (NA_FILL, "Dark grey: not needed for this row")]):
        c = rm.cell(r0 + 1 + k, 2, txt)
        c.fill, c.font, c.border = fill, f(), BORDER
        rm.merge_cells(start_row=r0 + 1 + k, start_column=2, end_row=r0 + 1 + k, end_column=4)
    r1 = r0 + 6
    rm.cell(r1, 2, "Worked example (for illustration only: not real data)").font = f(True)
    ex_hdr = ["Indicator", "Landscape", "Total", "Female", "Male", "Youth", "Source"]
    for c, h in enumerate(ex_hdr):
        x = rm.cell(r1 + 1, 2 + c, h)
        x.font, x.fill, x.border = f(True, "FFFFFF"), HDR_FILL, BORDER
    ex = ["O1.1-2 CBO members trained", "Tsavo", 42, 25, 17, 19, "Attendance sheet, 14 Aug workshop"]
    for c, v in enumerate(ex):
        x = rm.cell(r1 + 2, 2 + c, v)
        x.font, x.border = f(), BORDER
        x.alignment = Alignment(wrap_text=True, vertical="top")
    rm.row_dimensions[r1 + 2].height = 30
    rm.cell(r1 + 4, 2, f"Youth means {CFG['youth_definition']} (to be confirmed with the donor). "
                      "Youth are counted within Female and Male, not in addition to them.").font = f(italic=True, color="595959")

    # ------------------------------------------------------------ Quarterly Return
    ws = wb.create_sheet("Quarterly Return", 1)
    ws.sheet_view.showGridLines = False
    ws["A1"] = f"Quarterly return: {partner}"
    ws["A1"].font = f(True, "1F5C4D", 14)
    ws["A2"] = "Yellow cells are yours to fill. Blank = not reported. Zero = reported, and nothing happened."
    ws["A2"].font = f(italic=True, color="595959")
    meta = [("Partner", partner, False), ("Reporting period", None, True), ("Prepared by", None, True),
            ("Date submitted", None, True)]
    for k, (lab, val, inp) in enumerate(meta):
        ws.cell(3 + k, 1, lab).font = f(True)
        c = ws.cell(3 + k, 2, val)
        c.font, c.border = f(), BORDER
        c.fill = INPUT_FILL if inp else CALC_FILL
    ws["B6"].number_format = "yyyy-mm-dd"
    heads = ["Code", "Indicator", "Unit", "Report as", "Landscape", "Total", "Female", "Male", "Youth",
             "Source document", "Reference (file / page)", "Notes", "Check"]
    for c, h in enumerate(heads, 1):
        x = ws.cell(HEADER_ROW, c, h)
        x.font, x.fill, x.border = f(True, "FFFFFF"), HDR_FILL, BORDER
        x.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[HEADER_ROW].height = 30

    LOGRNG = lambda col: f"Events_Log!${col}${LOG_FIRST}:${col}${LOG_LAST}"
    r = FIRST_ROW
    level = None
    for i in mine:
        for ls_code in i["landscapes"]:
            if i["level"] != level:
                level = i["level"]
                ws.cell(r, 1, level).font = f(True, "1F5C4D")
                for c in range(1, 14):
                    ws.cell(r, c).fill = LEVEL_FILL
                r += 1
            sum_people = i["people"] and i["calc"] == "sum"
            report_as = "Current level" if i["calc"] == "latest" else "New this quarter"
            vals = [i["code"], i["name"], i["unit"], report_as, LAND[ls_code]]
            for c, v in enumerate(vals, 1):
                x = ws.cell(r, c, v)
                x.font, x.border = f(), BORDER
                x.alignment = Alignment(wrap_text=True, vertical="top")
            # Total / Female / Male / Youth
            for c in range(6, 10):
                x = ws.cell(r, c)
                x.border = BORDER
                x.font = Font(name=FONT, size=10, color="0000FF")
                x.number_format = "#,##0.##"
                x.alignment = Alignment(vertical="top")
                x.fill = INPUT_FILL
            if i["people"] and i["calc"] == "latest":
                ws.cell(r, 8).fill = NA_FILL   # Male not needed: Total = headline %, Female = % women, Youth = % youth
            if not i["people"]:
                for c in (7, 8, 9):
                    ws.cell(r, c).fill = NA_FILL
            if sum_people:
                crit = f'{LOGRNG("I")},$B$4,{LOGRNG("C")},$A{r},{LOGRNG("B")},$E{r}'
                for c, col in zip((6, 7, 8, 9), ("H", "E", "F", "G")):
                    x = ws.cell(r, c)
                    x.value = f'=IF(COUNTIFS({crit})=0,"",SUMIFS({LOGRNG(col)},{crit}))'
                    x.fill = CALC_FILL
                    x.font = f()
            for c in (10, 11, 12):
                x = ws.cell(r, c)
                x.fill, x.border, x.font = INPUT_FILL, BORDER, Font(name=FONT, size=10, color="0000FF")
                x.alignment = Alignment(wrap_text=True, vertical="top")
            # check column
            if sum_people:
                chk = (f'=IF(F{r}="","",IF(AND(ISNUMBER(G{r}),ISNUMBER(H{r}),G{r}+H{r}<>F{r}),'
                       f'"Female + Male must equal Total",IF(AND(ISNUMBER(I{r}),I{r}>F{r}),"Youth cannot exceed Total","OK")))')
            elif "%" in i["unit"] and i["calc"] == "latest":
                chk = f'=IF(F{r}="","",IF(OR(F{r}>100,F{r}<0),"A percentage must be 0-100","OK"))'
            else:
                chk = f'=IF(F{r}="","",IF(AND(ISNUMBER(G{r}),ISNUMBER(H{r}),G{r}+H{r}<>F{r}),"Female + Male must equal Total","OK"))' \
                    if i["people"] else f'=IF(F{r}="","","OK")'
            x = ws.cell(r, 13, chk)
            x.font, x.border, x.fill = f(), BORDER, CALC_FILL
            ws.row_dimensions[r].height = 42
            r += 1
    last = r - 1

    dv_q = DataValidation(type="list", formula1=f"=Lists!$A$2:$A${n_q + 1}", allow_blank=True)
    dv_s = DataValidation(type="list", formula1=f"=Lists!$C$2:$C${n_s + 1}", allow_blank=True)
    dv_n = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True,
                          errorTitle="Number needed", error="Enter a number of 0 or more.")
    for d in (dv_q, dv_s, dv_n):
        ws.add_data_validation(d)
    dv_q.add("B4")
    dv_s.add(f"J{FIRST_ROW}:J{last}")
    # negative values allowed only for the % change indicator, so skip validation on those rows
    for rr in range(FIRST_ROW, last + 1):
        code = ws.cell(rr, 1).value
        if code and code != "SO2-4" and not str(code).startswith(("Impact", "Outcome", "Output")):
            dv_n.add(f"F{rr}:I{rr}")

    for col, w in zip("ABCDEFGHIJKLM", (9, 46, 12, 14, 11, 10, 10, 10, 10, 20, 24, 28, 24)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = ws.cell(FIRST_ROW, 3)

    # ------------------------------------------------------------ Events_Log
    lg = wb.create_sheet("Events_Log", 2)
    lg.sheet_view.showGridLines = False
    lg["A1"] = "Events log (optional): trainings, meetings and other events with participants"
    lg["A1"].font = f(True, "1F5C4D", 14)
    lg["A2"] = ("Copy one line per event from your attendance sheets. Pick the indicator code that the event counts toward. "
                "Youth = participants aged 18-35 (counted inside Female and Male). The Quarterly Return sheet picks these up automatically.")
    lg["A2"].font = f(italic=True, color="595959")
    lg["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    lg.merge_cells("A2:J3")
    lg.row_dimensions[2].height = 20
    heads = ["Date", "Landscape", "Indicator code", "Event / activity", "Female", "Male", "Youth (of F+M)", "Total",
             "Quarter", "Attendance sheet (file / page)"]
    for c, h in enumerate(heads, 1):
        x = lg.cell(LOG_HEADER, c, h)
        x.font, x.fill, x.border = f(True, "FFFFFF"), HDR_FILL, BORDER
        x.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    lg.row_dimensions[LOG_HEADER].height = 30
    for rr in range(LOG_FIRST, LOG_LAST + 1):
        for c in range(1, 11):
            x = lg.cell(rr, c)
            x.border = BORDER
            x.font = Font(name=FONT, size=10, color="0000FF")
            x.fill = INPUT_FILL
        lg.cell(rr, 1).number_format = "yyyy-mm-dd"
        lg.cell(rr, 8, f'=IF(AND(E{rr}="",F{rr}=""),"",N(E{rr})+N(F{rr}))').fill = CALC_FILL
        lg.cell(rr, 8).font = f()
        lg.cell(rr, 9, f'=IF(A{rr}="","",YEAR(A{rr})&"-Q"&ROUNDUP(MONTH(A{rr})/3,0))').fill = CALC_FILL
        lg.cell(rr, 9).font = f()
    dv_l = DataValidation(type="list", formula1=f"=Lists!$B$2:$B${n_l + 1}", allow_blank=True)
    dv_c = DataValidation(type="list", formula1=f"=Lists!$D$2:$D${n_codes + 1}", allow_blank=True)
    dv_p = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="0", allow_blank=True,
                          errorTitle="Whole number needed", error="Enter a whole number of 0 or more.")
    dv_d = DataValidation(type="date", operator="greaterThan", formula1="43831", allow_blank=True,
                          errorTitle="Date needed", error="Enter a date, e.g. 2026-08-14.")
    for d in (dv_l, dv_c, dv_p, dv_d):
        lg.add_data_validation(d)
    dv_l.add(f"B{LOG_FIRST}:B{LOG_LAST}")
    dv_c.add(f"C{LOG_FIRST}:C{LOG_LAST}")
    dv_p.add(f"E{LOG_FIRST}:G{LOG_LAST}")
    dv_d.add(f"A{LOG_FIRST}:A{LOG_LAST}")
    for col, w in zip("ABCDEFGHIJ", (12, 11, 14, 36, 9, 9, 12, 9, 10, 30)):
        lg.column_dimensions[col].width = w
    lg.freeze_panes = lg.cell(LOG_FIRST, 1)

    ls.sheet_state = "hidden"
    wb.active = 1
    out = os.path.join(ROOT, "templates", f"HiH_Quarterly_Return_{slug(partner)}.xlsx")
    wb.save(out)
    return out, len(mine), last - FIRST_ROW + 1


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "templates"), exist_ok=True)
    for p in CFG["partners"]:
        print(build(p))
