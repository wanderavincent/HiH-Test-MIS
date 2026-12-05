# Harmony in Habitat: Monitoring Information System (MIS)

A dashboard for the EU-funded Harmony in Habitat project (WWF-Kenya with KWCA, TTWCA, Rhino Ark and CIFOR-ICRAF). It shows all 41 logframe indicators against the baseline, the 2026 target, the 2027 milestone and the 2030 target, by Mau and Tsavo, women, men and youth, and partner.

> **This GitHub repository is the public demo. Every figure in it is invented** (a banner says so on the page). Real project data is built on the MEL laptop and is never pushed here.

## How it fits together

```
Partners ──► Quarterly tracker (one per partner, MEL/Quarterly Tracker/)
                 │  one row per activity/result: value, women, men, youth, IP, MoV link
                 ▼
WWF MEL ──► HiH project database (MEL/Database/HiH_Project_Database_*.xlsx)
                 │  verified cumulative values, MEL status and notes, activity records
                 ▼
          Update_MIS.bat  ─►  data/mis.js + data/csv/*.csv
                 ▼                       ▼
          index.html (the MIS)     Power BI (powerbi/)
```

## Each quarter (on the MEL laptop)
1. Save the partners' quarterly trackers into `MEL/Quarterly Tracker/` and update the database as usual.
2. Double-click **`Update_MIS.bat`** in the MIS folder. It rebuilds the data and opens the dashboard.
3. Use the **Quarterly report** tab (print or save as PDF) and send each partner their one-page summary from the **Partners** tab.
4. Work through the **Data quality** tab with partners (missing MoV links, missing values, women/men splits, database vs tracker gaps).

If you move the database, edit one line in `config/sources.json`. `*` in a path picks the newest matching file.

## Which file owns what
| Field | Source of truth |
|---|---|
| Verified cumulative totals, MEL status, notes, baseline/target wording | HiH project database, Indicator Summary |
| Survey levels (BNS, NRGT, IMET, FCS, GIS, welfare, % women/youth) | Database Indicator Summary text, e.g. `MAU: 41% / TSV: 20%`, `F 27% / Y 29% / IP 0%`, `53% (2023)` |
| Crime incidents (SO2-2) | Database Incidents sheet: crime records only; Mau = # trees felled, Tsavo = # incidents |
| Activities per quarter, partner, landscape, women/men/youth/IP, MoV links | Quarterly trackers |
| Direction, landscapes, numeric baselines/targets, partner allocation, status thresholds | `scripts/make_registry.py` → `config/registry.json` |

When the two disagree the database value is shown and the gap is listed on the Data quality tab, so fix the file that is wrong.

## Tabs
Overview · Indicator table (IPTT, with an Excel download) · Mau and Tsavo · Women, men and youth · Partners (reporting record, contribution, one-page partner summary) · Data quality · Quarterly report (printable) · About.

## How status is worked out
Plan line: baseline at 1 April 2025, then the 2026 target, the 2027 milestone and the 2030 target. **On track** = at least 90% of the expected progress, **At risk** = 60–89%, **Off track** = under 60%. Lower-is-better indicators count downwards. Survey indicators show "Baseline only" until a new round is measured. Indicators with separate Mau and Tsavo targets are judged per landscape. The thresholds are in `scripts/make_registry.py` (`status_rules`).

## Files
| Path | What |
|---|---|
| `index.html` | The dashboard. Opens straight from the folder; no server needed |
| `Update_MIS.bat` | Rebuild and open (uses Anaconda's Python if present) |
| `config/sources.json` | Where the database and trackers are |
| `config/registry.json` | Indicator rules: direction, landscapes, numeric baselines/targets, partners. Edit `scripts/make_registry.py` and run it |
| `scripts/build_mis.py` | Reads the database and trackers, works out progress and status, writes `data/` |
| `scripts/fetch_kobo.py` | Optional: pulls Kobo submissions as aggregated entries (`--list` shows the forms) |
| `tools/make_quarterly_tracker.py` | Converted the monthly tracker into the quarterly one |
| `data/csv/` | Tables for Power BI and Excel |
| `powerbi/` | Power Query, DAX, WWF theme and a page-by-page guide |

## Demo site
`python scripts/generate_demo.py && python scripts/build_mis.py --demo` rebuilds the invented data. The GitHub Action does this on demand.
