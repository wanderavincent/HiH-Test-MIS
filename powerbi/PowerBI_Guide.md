# Harmony in Habitat: Power BI guide

**Open `project\HiH_MIS.pbip`.** It is the master copy: the model plus the 7 report pages. `HiH_MIS.pbix` is an export of it for sharing; if it is older than the project, open the project and use File > Save as > `HiH_MIS.pbix` to refresh it.

## 1. Each quarter
1. Run `Update_MIS.bat` so `data\csv\` is current.
2. Open `project\HiH_MIS.pbip` and click **Refresh**.
3. Optional: File > Save as > `HiH_MIS.pbix` to share a single file.

Checked against the web MIS for Y2 Q2: 7 on track or met, 0 at risk, 23 off track (30 assessed); O1.1-2 = 143 (plan 128.4); O2.3-1 = 9.5 km.

## 1b. Rebuilding the model from scratch
Power BI Desktop > blank report > **TMDL view**. Paste all of `hih_model.tmdl` and click **Apply** (9 tables, 9 relationships, 43 measures; change `CsvFolder` on line 3 if the MIS folder moved), then Refresh. `build_report.py` keeps `hih_model.tmdl` in step with the project each time it runs. The older `hih_queries.pq` and `hih_measures.dax` snippets are retired.

## 2. Report pages: generated, not hand-built
The seven pages are written by `build_report.py` into a Power BI project (.pbip), in the WWF theme (`HiH_theme.json`).

1. Save the model as a project once: File > Save as > Power BI project files (`project\HiH_MIS.pbip`), then close Power BI.
2. Run `python build_report.py project/HiH_MIS.Report` from this folder. It rewrites the pages, registers the theme and adds 13 helper measures to the model. Old page folders are moved to `powerbi\_to_delete` (you can empty it).
3. Open `project\HiH_MIS.pbip`. Change the layout by editing `build_report.py` and re-running it with Power BI closed; edits made by hand in Power BI are overwritten on the next run.

| Page | What it shows |
|---|---|
| Overview | Cards (on track or met, at risk, off track, assessed, partners reporting) and status chart, all following Landscape; table of off-track and at-risk indicators (split indicators listed under All when Mau or Tsavo needs attention, with both statuses) |
| Indicator table | All indicators with baseline, result, plan now, 2026/2027/2030 targets, % of 2030 and status (coloured); matrix of what was reported in every quarter (follows Landscape, not the quarter slicer) |
| Mau and Tsavo | Bars by landscape (Mau green, Tsavo orange); table of split indicators with Mau and Tsavo values and status |
| Women, men and youth | Women, men, Year 2 not split, and the Year 1 opening balance (reported without a split) by indicator; youth share; numbers table. "Split by sex (Year 2)" is on Year 2 entries only |
| Partners | Partner slicer (Partners table: filters tracker counts, entries and checks); entries, MoV and issues by partner and quarter; entries list |
| Data quality | Partner and check-type slicers; open checks; share of tracker and database entries with a MoV link (Year 1 report rows excluded); checks by issue and list |
| Indicator trend | Result against the plan line for one indicator (opens on O1.1-1; OTHER not listed), with the entries behind it, following Landscape. Split indicators need Landscape = Mau or Tsavo |

"Results up to", "Landscape" and "Partner" are synced across pages. Leaving "Results up to" empty (All) shows the latest quarter; pick a quarter to see results as they stood then.

## 3. Notes
- Model and pages checked in Power BI Desktop on 5 Dec 2026: Y2 Q2 gives 7 on track or met, 0 at risk, 23 off track, 30 assessed, as in the web MIS.
- Tables have no grand-total row on purpose: indicators have different units, so a total would be meaningless.
- Status counts (Units On Track etc.) count each split indicator once per landscape and every other indicator once, as the web MIS does.
- Indicators with separate Mau and Tsavo targets (IMP-1, IMP-3, IMP-4, SO1-1, SO2-1, SO2-2, SO2-3, SO3-1) have an ALL row with status "Judged project-wide" and no value for survey levels; show them by landscape.
- Indicators that run in one landscape only (e.g. O2.3-1 Mau, O2.3-2 Tsavo) carry the same row under ALL and under that landscape.
- `indicators.csv` includes an `OTHER` row so other-reach entries and checks join cleanly; the `note` column in progress.csv explains partial data (e.g. "Tsavo only; Mau not reported").
- The CSVs hold aggregated values and activity descriptions only, no names or GPS points.
- Auto date/time is off: `Periods` is the calendar, so the hidden date tables Power BI used to add are gone.
- A Landscape of Mau or Tsavo leaves out SOK-wide entries, as on the Mau and Tsavo page.
