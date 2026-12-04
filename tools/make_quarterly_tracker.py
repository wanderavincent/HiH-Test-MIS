#!/usr/bin/env python3
"""One-off: turn HiH_Monthly_Indicator_Tracker_Y2.xlsx into HiH_Quarterly_Indicator_Tracker_Y2.xlsx.

  python tools/make_quarterly_tracker.py <monthly.xlsx> <quarterly.xlsx>

Keeps every entry, the Indicators sheet and the styling. Changes:
  * 'Monthly Entry'  -> 'Quarterly Entry'  (column C 'Reporting quarter'; months mapped to project quarters)
  * 'Monthly Tracker'-> 'Quarterly Tracker' (4 quarter columns instead of 12 months; adds Women, Men,
                                             Youth and % women for Year 2)
  * Lists, data checks and instructions updated for quarterly reporting
"""
import copy
import sys

import openpyxl
from openpyxl.formatting.formatting import ConditionalFormattingList
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

Q = ["Y2 Q1 (Apr–Jun 2026)", "Y2 Q2 (Jul–Sep 2026)", "Y2 Q3 (Oct–Dec 2026)", "Y2 Q4 (Jan–Mar 2027)"]
MONTH_Q = {"Apr 2026": 0, "May 2026": 0, "Jun 2026": 0, "Jul 2026": 1, "Aug 2026": 1, "Sep 2026": 1,
           "Oct 2026": 2, "Nov 2026": 2, "Dec 2026": 2, "Jan 2027": 3, "Feb 2027": 3, "Mar 2027": 3}
E = "'Quarterly Entry'"
FIRST, LAST = 6, 47          # tracker rows (indicators + OTHER)
ER0, ER1 = 5, 504            # entry rows


def main(src, dst):
    wb = openpyxl.load_workbook(src)
    # ------------------------------------------------------------------ rename sheets, fix references
    wb["Monthly Entry"].title = "Quarterly Entry"
    wb["Monthly Tracker"].title = "Quarterly Tracker"
    for ws in wb:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and "Monthly Entry" in c.value:
                    c.value = c.value.replace("'Monthly Entry'", E).replace("Monthly Entry", "Quarterly Entry")

    # ------------------------------------------------------------------ Lists: quarters
    ls = wb["Lists"]
    for r in range(1, 13):
        ls.cell(r, 2).value = Q[r - 1] if r <= 4 else None

    # ------------------------------------------------------------------ Entry sheet
    en = wb["Quarterly Entry"]
    en["A1"] = "QUARTERLY ENTRY – one row per activity/result"
    en["C4"] = "Reporting quarter"
    unknown = []
    for r in range(ER0, ER1 + 1):
        v = en.cell(r, 3).value
        if v in MONTH_Q:
            en.cell(r, 3).value = Q[MONTH_Q[v]]
        elif v not in (None, "") and v not in Q:
            unknown.append((r, v))
        en.cell(r, 22).value = (
            f'=IF(D{r}="","",IF(AND(ISNUMBER(M{r}),ISNUMBER(N{r}),ISNUMBER(K{r}),M{r}+N{r}<>K{r}),"Women + Men ≠ Value",'
            f'IF(AND(ISNUMBER(O{r}),ISNUMBER(K{r}),O{r}>K{r}),"Youth > Value",IF(AND(ISNUMBER(P{r}),ISNUMBER(K{r}),P{r}>K{r}),"IP > Value",'
            f'IF(OR(B{r}="",C{r}=""),"Partner/quarter missing",IF(AND(Q{r}="Completed",S{r}=""),"MoV link missing","OK"))))))')
    for dv in en.data_validations.dataValidation:
        if dv.formula1 == "Lists!$B$1:$B$12":
            dv.formula1 = "Lists!$B$1:$B$4"
    if unknown:
        print("Reporting month not recognised (left as is):", unknown)

    # ------------------------------------------------------------------ Tracker sheet
    tr = wb["Quarterly Tracker"]
    tr["A1"] = "QUARTERLY INDICATOR TRACKER – Project Year 2 (Apr 2026 – Mar 2027)"
    tr["F3"] = ("Counts: sum of 'Value' entered for the quarter. Periodic indicators (%, scores): average of the "
                "values entered in the quarter. Cumulative = Year 1 + Year 2 (all partners only).")
    st_q = {r: copy.copy(tr.cell(r, 9)._style) for r in range(5, LAST + 1)}     # month column style
    st_tot = {r: copy.copy(tr.cell(r, 21)._style) for r in range(5, LAST + 1)}  # 'Year 2 total' style
    st_cum = {r: copy.copy(tr.cell(r, 22)._style) for r in range(5, LAST + 1)}
    st_pct = {r: copy.copy(tr.cell(r, 23)._style) for r in range(5, LAST + 1)}
    st_n = {r: copy.copy(tr.cell(r, 24)._style) for r in range(5, LAST + 1)}
    for r in range(5, LAST + 1):          # clear I:X
        for c in range(9, 25):
            tr.cell(r, c).value = None
    heads = Q + ["Year 2 total (Apr 26–Mar 27)", "Cumulative to date", "% of 2026 target", "Entries this year (#)",
                 "Women (Y2)", "Men (Y2)", "Youth (Y2)", "% women (Y2)"]
    styles = [st_q] * 4 + [st_tot, st_cum, st_pct, st_n, st_tot, st_tot, st_tot, st_pct]
    for k, (h, s) in enumerate(zip(heads, styles)):
        col = 9 + k
        for r in range(5, LAST + 1):
            tr.cell(r, col)._style = copy.copy(s[r])
        tr.cell(5, col).value = h
    rng = lambda col: f"{E}!${col}${ER0}:${col}${ER1}"
    for r in range(FIRST, LAST + 1):
        base = f'{rng("B")},$E$3,{rng("D")},$A{r},{rng("C")},'
        for k in range(4):
            col = openpyxl.utils.get_column_letter(9 + k)
            crit = base + f"{col}$5"
            tr.cell(r, 9 + k).value = (
                f'=IF(COUNTIFS({crit},{rng("K")},"<>")=0,"",IF($E{r}="Periodic",AVERAGEIFS({rng("K")},{crit}),'
                f'SUMIFS({rng("K")},{crit})))')
        tr.cell(r, 13).value = f'=IF($E{r}="Periodic","–",SUM(I{r}:L{r}))'
        tr.cell(r, 14).value = f'=IF($E{r}="Periodic","–",IF($A{r}="OTHER",M{r},N(H{r})+M{r}))'
        tr.cell(r, 15).value = f'=IF(AND(ISNUMBER(G{r}),ISNUMBER(N{r})),IF(G{r}>0,N{r}/G{r},""),"")'
        tr.cell(r, 16).value = f'=COUNTIFS({rng("B")},$E$3,{rng("D")},$A{r})'
        for k, col in enumerate("MNO"):
            tr.cell(r, 17 + k).value = (f'=IF(COUNTIFS({rng("B")},$E$3,{rng("D")},$A{r},{rng(col)},"<>")=0,"",'
                                        f'SUMIFS({rng(col)},{rng("B")},$E$3,{rng("D")},$A{r}))')
        tr.cell(r, 20).value = f'=IF(AND(ISNUMBER(Q{r}),ISNUMBER(R{r})),IF(Q{r}+R{r}>0,Q{r}/(Q{r}+R{r}),""),"")'
        tr.cell(r, 15).number_format = "0%"
        tr.cell(r, 20).number_format = "0%"
    for col, w in zip("IJKLMNOPQRST", (13, 13, 13, 13, 12, 12, 10, 10, 10, 10, 10, 10)):
        tr.column_dimensions[col].width = w
    for col in "UVWX":
        tr.column_dimensions[col].width = 9
    tr.row_dimensions[5].height = 45
    # conditional formatting on the new ranges
    old = tr.conditional_formatting
    tr.conditional_formatting = ConditionalFormattingList()
    for cf in old:
        for rule in cf.rules:
            if str(cf.sqref).startswith("I6"):
                tr.conditional_formatting.add(f"I{FIRST}:L{LAST}", rule)
            elif str(cf.sqref).startswith("W6"):
                tr.conditional_formatting.add(f"O{FIRST}:O{LAST}", rule)

    # ------------------------------------------------------------------ Instructions
    ins = wb["Instructions"]
    ins["A1"] = "HARMONY IN HABITAT – QUARTERLY INDICATOR TRACKER"
    ins["A2"] = ("Project Year 2 (April 2026 – March 2027). One workbook per partner; send to WWF-Kenya MEL within "
                 "10 days of the end of each quarter (by 10 Jul, 10 Oct, 10 Jan, 10 Apr), before the narrative report.")
    ins["A5"] = ("1. 'Quarterly Entry' – add one row for each activity or result in the quarter (a training, meeting, "
                 "patrol, plan, area restored…). Fill the yellow columns; grey columns fill themselves.")
    ins["A6"] = ("2. 'Quarterly Tracker' – totals per indicator per quarter, cumulative progress and the Year 2 split by "
                 "women, men and youth. Choose your organisation in cell C3 to see only your entries.")
    ins["A13"] = "• Count each person/CBO once per indicator. Do not re-enter a CBO already counted for O1.1-1 in an earlier quarter."
    ins["A14"] = ("• Upload the MoV to the shared folder (MEL / MoVs / <Partner> / <quarter> /) and paste the link in "
                  "'Link to MoV'.")
    ins["A18"] = ("Rows for Apr–Sep 2026 were pre-filled from the partner quarterly reports and the Year 1 report "
                  "(converted from the monthly tracker). Please check them, correct where needed, and add any missing results.")
    ins["A19"] = ("Why quarterly: the tracker is the indicator annex of your quarterly report. Send it first; WWF-Kenya "
                  "MEL returns a one-page results summary you can paste into your narrative report.")
    ins["A19"].font = Font(name=ins["A18"].font.name or "Calibri", italic=True, size=ins["A18"].font.size or 11)
    wb.active = wb.sheetnames.index("Quarterly Entry")
    wb.save(dst)
    print("saved", dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
