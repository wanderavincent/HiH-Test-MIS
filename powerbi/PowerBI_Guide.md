# Harmony in Habitat: Power BI build guide

The status maths is already done by `build_mis.py`, so Power BI only displays it. I could not test these files in Power BI Desktop: expect a small fix or two on first load.

## 1. Load (about 10 minutes)
1. Run `Update_MIS.bat` once so `data\csv\` is up to date.
2. Power BI Desktop > Home > Get data > Blank query > Advanced editor. Paste each block of `hih_queries.pq` as its own query, named as its heading (`CsvFolder`, `fnCsv`, `Indicators`, `Periods`, `Progress`, `Entries`, `Reporting`, `DataChecks`). Change `CsvFolder` if the MIS folder moves.
3. View > Themes > Browse for themes > `HiH_theme.json` (WWF colours).
4. Model view: make the relationships listed at the top of `hih_measures.dax`; sort `Periods[short]` by `Periods[sort]`.
5. Paste `hih_measures.dax`: the `LandscapeSel` table first (New table), then each measure (New measure).
6. Each quarter: run `Update_MIS.bat`, then Refresh in Power BI.

## 2. Pages (slicers on every page: Periods[label], LandscapeSel[Landscape])
| Page | Visuals |
|---|---|
| Overview | Cards: Units On Track / Units Assessed, Units Off Track, Partners Reported, Open Checks. 100% stacked bar of Units On Track / At Risk / Off Track. Table "needs attention" filtered to Status Code = off_track |
| Indicator table | Matrix: rows Indicators[level] > indicator_code > indicator; values Result, Target 2026, Milestone 2027, Target 2030, Progress To Target (data bars), Status (font colour = Status Colour). Second matrix: rows indicator_code, columns Periods[short], values Reported In Quarter (the IPTT) |
| Mau and Tsavo | Clustered bar: axis indicator_code, legend Progress[landscape] filtered to MAU, TSV, value Result (Mau #007932, Tsavo #F07D00) |
| Women, men and youth | 100% stacked bar of Women / Men by indicator (filter Indicators[people] = Y); bar of Youth; card Sex Split Coverage |
| Partners | Matrix rows Reporting[partner], columns Reporting[period], values Reporting[entries] with background colour rules; table of Entries by partner |
| Data quality | Table of DataChecks; bar chart of DataChecks[issue] counts; card MoV Linked Share |
| Drill-through | Drill-through on Indicators[indicator_code]: line chart Periods[short] vs Result and Plan Now; table of Entries |

## 3. Notes
- **Experimental:** not yet tested in Power BI Desktop. Check a few numbers against the web MIS before using it for reporting.
- Indicators with separate Mau and Tsavo targets (IMP-1, IMP-3, IMP-4, SO1-1, SO2-1, SO2-2, SO2-3, SO3-1) have an ALL row with status "Judged project-wide" and no value for survey levels; show them by landscape.
- Indicators that run in one landscape only (e.g. O2.3-1 Mau, O2.3-2 Tsavo) carry the same row under ALL and under that landscape.
- `indicators.csv` includes an `OTHER` row so other-reach entries and checks join cleanly; the `note` column in progress.csv explains partial data (e.g. "Tsavo only; Mau not reported").
- The CSVs hold aggregated values and activity descriptions only, no names or GPS points.
