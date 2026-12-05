# Harmony in Habitat: Power BI build guide

The status maths is already done by `build_mis.py`, so Power BI only displays it. I could not test these files in Power BI Desktop: expect a small fix or two on first load.

## 1. Fastest way: paste the whole model (2 minutes, tested 5 Dec 2026)
1. Run `Update_MIS.bat` so `data\csv\` is current.
2. Power BI Desktop > blank report > **TMDL view** (left bar). Paste all of `hih_model.tmdl` and click **Apply**. This creates the 8 tables, 6 relationships and 26 measures. Change the `CsvFolder` path on line 3 first if the MIS folder has moved.
3. Click **Refresh now** in the yellow banner. Expected row counts: Indicators 42, Periods 6, Progress 125, Entries 50, Reporting 15 (Y2 Q2 data).
4. Apply the WWF theme (View > Themes > Browse > `HiH_theme.json`) and build the pages below.
`HiH_MIS.pbix` in this folder already has the model loaded; open it and press Refresh each quarter.

Checked against the web MIS for Y2 Q2: 7 on track or met, 0 at risk, 23 off track (30 assessed); O1.1-2 = 143 (plan 128.4); O2.3-1 = 9.5 km.

## 1b. Manual way (if TMDL view is not available)
1. Run `Update_MIS.bat` once so `data\csv\` is up to date.
2. Power BI Desktop > Home > Get data > Blank query > Advanced editor. Paste each block of `hih_queries.pq` as its own query, named as its heading (`CsvFolder`, `fnCsv`, `Indicators`, `Periods`, `Progress`, `Entries`, `Reporting`, `DataChecks`). Change `CsvFolder` if the MIS folder moves.
3. View > Themes > Browse for themes > `HiH_theme.json` (WWF colours).
4. Model view: make the relationships listed at the top of `hih_measures.dax`; sort `Periods[short]` by `Periods[sort]`.
5. Paste `hih_measures.dax`: the `LandscapeSel` table first (New table), then each measure (New measure).
6. Each quarter: run `Update_MIS.bat`, then Refresh in Power BI.

## 2. Report pages: generated, not hand-built
The seven pages are written by `build_report.py` into a Power BI project (.pbip), in the WWF theme (`HiH_theme.json`).

1. Save the model as a project once: File > Save as > Power BI project files (`project\HiH_MIS.pbip`), then close Power BI.
2. Run `python build_report.py project/HiH_MIS.Report` from this folder. It rewrites the pages, registers the theme and adds 13 helper measures to the model. Old page folders are moved to `powerbi\_to_delete` (you can empty it).
3. Open `project\HiH_MIS.pbip`. Change the layout by editing `build_report.py` and re-running it with Power BI closed; edits made by hand in Power BI are overwritten on the next run.

| Page | What it shows |
|---|---|
| Overview | Cards (on track or met, at risk, off track, assessed, partners reporting); status column chart; table of off-track and at-risk indicators with the database MEL rating |
| Indicator table | All indicators with baseline, result, plan now, 2026/2027/2030 targets, % of 2030 and status (coloured); matrix of what was reported each quarter |
| Mau and Tsavo | Bars by landscape (Mau green, Tsavo orange); table of split indicators with Mau and Tsavo values and status |
| Women, men and youth | Women / men / not split by indicator; youth share; numbers table |
| Partners | Entries and MoV by partner and quarter; entries by partner; entries list |
| Data quality | Open checks, share of entries with a MoV link, checks by issue, checks to follow up |
| Indicator trend | Result against the plan line, quarter by quarter, for one indicator (opens on O1.1-1), with the entries behind it |

"Results up to" and "Landscape" are synced across pages. Leaving "Results up to" empty (All) shows the latest quarter; pick a quarter to see results as they stood then.

## 3. Notes
- Model and pages checked in Power BI Desktop on 5 Dec 2026: Y2 Q2 gives 7 on track or met, 0 at risk, 23 off track, 30 assessed, as in the web MIS.
- Tables have no grand-total row on purpose: indicators have different units, so a total would be meaningless.
- Status counts (Units On Track etc.) count each split indicator once per landscape and every other indicator once, as the web MIS does.
- Indicators with separate Mau and Tsavo targets (IMP-1, IMP-3, IMP-4, SO1-1, SO2-1, SO2-2, SO2-3, SO3-1) have an ALL row with status "Judged project-wide" and no value for survey levels; show them by landscape.
- Indicators that run in one landscape only (e.g. O2.3-1 Mau, O2.3-2 Tsavo) carry the same row under ALL and under that landscape.
- `indicators.csv` includes an `OTHER` row so other-reach entries and checks join cleanly; the `note` column in progress.csv explains partial data (e.g. "Tsavo only; Mau not reported").
- The CSVs hold aggregated values and activity descriptions only, no names or GPS points.
