# Harmony in Habitat: Monitoring Information System (MIS)

A light-weight MIS for the EU-funded Harmony in Habitat project (Mau and Tsavo landscapes). It shows progress on all 41 logframe indicators against the baseline, the 2027 milestone and the 2030 target, by landscape, gender and youth, and shows which partners have reported.

**Live page (GitHub Pages):** `https://wanderavincent.github.io/HiH-Test-MIS/` (once Pages is switched on, see below)

> **This repository is a public demo. All figures in it are invented** (flagged `is_demo = Y`, with a banner on the page). Do not put real partner data, household records or GPS points here. For real data use the private `HIH_Project` repo, or keep the CSVs in OneDrive/SharePoint and use Power BI.

## How data gets in

Partners have their own tools and are not keen on new ones, so there are two routes into **one** indicator table:

| Route | Who | How |
|---|---|---|
| **Quarterly return** (default) | Every partner | Fill the Excel template in `templates/` from the narrative report, financial report and attendance sheets. Optional `Events_Log` sheet turns attendance sheets into totals by sex and youth automatically. |
| **Kobo forms** (optional) | Partners who like them | Submissions are pulled **on request**, aggregated, and mapped to indicators. Raw submissions are never stored in the repo. |

There is no nightly job. Data refreshes when someone presses the button or drops a return in `data/inbox/`.

## Day to day

1. Partner sends the filled return. Save it into `data/inbox/` (GitHub: Add file > Upload files).
2. The **Refresh MIS data** workflow runs by itself (or run it: Actions > Refresh MIS data > Run workflow). It reads the returns, checks them (`data/csv/return_issues.csv` lists any problems), recomputes status and updates the page and the CSVs.
3. The MIS page and Power BI both read the refreshed files.

## Switching Kobo on

1. Kobo: Account settings > Security > API token. In this repo: Settings > Secrets and variables > Actions > **New repository secret** named `KOBO_TOKEN`. (If the account is on the global server, add a variable `KOBO_SERVER` = `https://kf.kobotoolbox.org`.)
2. Actions > Refresh MIS data > Run workflow with **Only list the forms** ticked. The log shows each form's uid, name and number of submissions.
3. For each form add a rule to `config/kobo_mapping.json` (example in `config/kobo_mapping.example.json`): which indicator it feeds, which fields hold the date, landscape, counts, women, men and youth.
4. Run the workflow again with **Also pull from KoboToolbox** ticked.

## Going from demo to real data
Untick **Include the demo data** when running the workflow (or set `include_demo` to `false` in `config/settings.json`) and delete `data/demo/`. Keep the repo private if partner returns are stored in it.

## What is where

| Path | What |
|---|---|
| `index.html` | The MIS page (no build step, no libraries) |
| `config/registry.json` | **The indicator register**: baselines, milestones, targets, direction, partners. Edit `scripts/make_registry.py` and run it to change an indicator. |
| `templates/` | One quarterly return workbook per partner (made by `scripts/build_template.py`) |
| `data/inbox/` | Partner returns waiting to be read |
| `data/csv/` | Clean tables for Power BI: `progress`, `values`, `indicators`, `periods`, `reporting_status` |
| `data/mis.json` | What the page reads |
| `powerbi/` | Power Query, DAX, theme and a page-by-page build guide |
| `scripts/` | `parse_returns`, `fetch_kobo`, `build_data`, `generate_demo`, `make_registry`, `build_template` |

## How status is worked out
Expected value = straight line from the baseline at project start to the 2027 milestone, then to the 2030 target (no milestone: straight to 2030). **On track** = at least 90% of the expected progress, **Watch** = 60-89%, **Off track** = under 60%. Works in both directions (lower is better for crime and degradation). Rolling indicators add up four quarters. Counts add up across partners; levels (%, scores) take the latest return, and the project-wide level is the average of Mau and Tsavo. Indicators with a TBD baseline or target are shown but not assessed.

## Assumptions to confirm
Project start 1 April 2025 and youth = 18-35 years (both confirmed); partner allocation of indicators is proposed (see `config/registry.json`); `O2.1-3` is the FSTP indicator that the MEL Plan IPTT numbers `1.1.3` (duplicate number).

## Rebuild locally
```
pip install openpyxl
python scripts/make_registry.py
python scripts/build_template.py
python scripts/generate_demo.py      # demo only
python scripts/parse_returns.py
python scripts/build_data.py
python -m http.server                # open http://localhost:8000
```
