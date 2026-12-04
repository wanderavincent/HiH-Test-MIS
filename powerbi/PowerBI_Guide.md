# Harmony in Habitat: Power BI build guide

I cannot open Power BI Desktop, so the `.pbix` is not included. Everything it needs is here, and none of it has been run in Desktop yet: expect to fix a typo or two in the DAX on first load. The status maths (on track / watch / off track) is already done in `progress.csv`, so Power BI only has to show it.

## 1. Load the data (about 10 minutes)
1. Power BI Desktop > **Home > Get data > Blank query** > Advanced editor. Paste each block from `hih_queries.pq`. Name the queries `BaseUrl`, `Indicators`, `Periods`, `Progress`, `Values`, `Reporting`.
2. **View > Themes > Browse for themes** > `HiH_theme.json`.
3. **Model view**: create the relationships listed at the top of `hih_measures.dax`; set `Periods[period]` to sort by `period_sort`.
4. **New table / New measure**: paste `hih_measures.dax` (the two DATATABLE slicer tables first, then the measures).
5. **Refresh** pulls the latest CSVs. When real data is in a private repo, point `BaseUrl` at a synced OneDrive/SharePoint folder instead (see the comment in the file).

## 2. Pages
Each page has the same slicer strip on top: **Period** (Periods[period], single select, dropdown), **Landscape** (LandscapeSel[Landscape], single select buttons), **Show** (ViewSel[Show], single select buttons: Total / Women / Men / Youth). Add a card with `[Demo Banner]` in an amber box at the top of every page while demo data is in use.

| Page | Visual | Fields |
|---|---|---|
| **1 Overview** | 4 cards | `[Units On Track]` of `[Units Assessed]`, `[Units Off Track]`, `[Returns Received]` of `[Returns Expected]` (filter Periods to the selected period), `[Return Completeness]` |
| | 100% stacked bar, one bar | Values: `[Units On Track]`, `[Units Watch]`, `[Units Off Track]`. Colours #0AAC23 / #FBB315 / #DC3C3D |
| | Table "Needs attention" | `Indicators[indicator_code]`, `Indicators[indicator]`, `[Result]`, `[Expected By Now]`, `[Status]`; filter visual: `[Status Code]` is off_track or watch |
| **2 Indicators** | Matrix | Rows: `Indicators[level]` > `Indicators[indicator_code]` > `Indicators[indicator]`. Values: `[Result]`, `[Baseline]`, `[Milestone 2027]`, `[Target 2030]`, `[Progress To Target]` (data bars), `[Status]` (font colour from `[Status Colour]`) |
| | Drill-through page "Indicator detail" | Drill-through field `Indicators[indicator_code]`. Line chart: Axis `Periods[period]`, Values `[Result]` and `[Expected By Now]` |
| **3 Who and where** | Stacked bar 100% | Axis `Indicators[indicator_code]` (filter to `people_disaggregated` = Y and `calc` = sum). Values `[Women Result]`, `[Men Result]`. Colours #6A4CE2 / #00B894 |
| | Bar | Same axis, Values `[Youth Share]` |
| | Clustered bar | Axis `Indicators[indicator_code]`, Legend `Progress[landscape]` (filter MAU, TSV), Values `[Result By Landscape]`. Colours #257DE0 (Mau) / #F47230 (Tsavo) |
| **4 Reporting** | Matrix | Rows `Reporting[partner]`, Columns `Reporting[period]`, Values `[Return Completeness]`; background colour rules from `[Reporting Colour]` |
| | Table | `Values[partner]`, `Values[period]`, `[Last Return Received]` |
| **5 Data notes** | Text box | Status rules, assumptions (project start, youth definition, proposed partner allocation) and the data source list (copy from the MIS "About the data" tab) |

## 3. Things to know
- **Split indicators** (IMP-1, IMP-3, IMP-4, SO1-1, SO2-1, SO2-2, SO3-1) have separate Mau and Tsavo targets. `[Result]` is blank for them when Landscape = All landscapes by design: show them with Landscape = Mau, then Tsavo, or use the clustered bar on page 3.
- **Status counts** count each landscape separately for those indicators, so they can be higher than the number of indicators. The web MIS counts the weaker landscape instead; the totals will differ slightly.
- **Disaggregation** is only available for indicators that count people. Women / Men / Youth views are blank for the others.
- **Privacy**: these CSVs hold aggregated indicator values only. No household records or GPS points.
