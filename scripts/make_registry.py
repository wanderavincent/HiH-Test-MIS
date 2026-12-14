#!/usr/bin/env python3
"""Builds config/registry.json and data/csv/indicators.csv: the single indicator registry.

Source: HiH logframe / EU MEL Plan IPTT (Oct 2024) and HiH_Database_v3 'Indicator Summary'.
Edit THIS file (or the JSON it writes) to add or change an indicator; the MIS, the
quarterly return template and Power BI all read the registry, so nothing else needs touching.

Conventions
  calc       'sum'    -> quarterly returns report NEW results in the quarter; progress = running total
             'rolling12' -> quarterly returns report NEW incidents in the quarter; progress = last 4 quarters
                            (compares like-for-like with the annual baseline, e.g. 763 logged trees in 2023)
             'latest' -> returns report the current level (%, score, area measured); progress = latest value
  direction  'up' = higher is better, 'down' = lower is better
  scope      'combined' -> one project-wide target (Mau + Tsavo together)
             'split'    -> separate Mau / Tsavo targets
  landscapes where results are reported: MAU, TSV or SOK (project-wide, not split)
  baseline / milestone (2027) / target (2030): numbers in the indicator's unit; null = TBD in the IPTT
  partners   PROPOSED reporting partner(s) -- confirm with the project coordinator
"""
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WWF, RA, CI = "WWF", "Rhino Ark", "CIFOR-ICRAF"
KT = "KWCA/TTWCA"   # expanded to KWCA and TTWCA below


def n(all=None, MAU=None, TSV=None):
    return {"all": all, "MAU": MAU, "TSV": TSV}


def ind(code, level, name, unit, calc, direction, partners, landscapes, scope="combined",
        people=False, periodicity="quarterly", route="quarterly_return",
        baseline=None, milestone=None, target=None, notes="", mix=None):
    # mix: participation targets from the logframe, e.g. {"women": 0.40} or {"women_youth": 0.50}
    return dict(code=code, level=level, name=name, unit=unit, calc=calc, direction=direction,
                partners=partners, landscapes=landscapes, scope=scope, people=people,
                periodicity=periodicity, route=route,
                baseline=baseline or n(), milestone=milestone or n(), target=target or n(),
                notes=notes, mix=mix or {})


R = []
# ---------------- Impact ----------------
R += [
    ind("IMP-1", "Impact", "PA connectivity: % of ecosystem covered by connected protected areas", "%", "latest", "up",
        [WWF], ["MAU", "TSV"], "split", periodicity="annual", route="gis_report",
        baseline=n(MAU=41, TSV=20), target=n(MAU=66, TSV=30), notes="WWF GIS / DOPA; 2024 baseline"),
    ind("IMP-2", "Impact", "Annual land cover change, natural to anthropic", "%", "latest", "down",
        [WWF], ["MAU"], periodicity="annual", route="gis_report",
        baseline=n(all=14.5), milestone=n(all=10), target=n(all=5), notes="Mau only; 2023 baseline"),
    ind("IMP-3", "Impact", "BNS household wellbeing score", "%", "latest", "up",
        [WWF], ["MAU", "TSV"], "split", periodicity="biennial", route="kobo_survey",
        baseline=n(MAU=60.5, TSV=71.6), notes="Targets TBD. BNS baseline 2025/26"),
    ind("IMP-4", "Impact", "Number of conflict events (natural resources / gender), per year", "# events", "rolling12", "down",
        [KT, WWF], ["MAU", "TSV"], "split", baseline=n(TSV=3), notes="Mau baseline and targets TBD"),
]
# ---------------- Outcomes ----------------
R += [
    ind("SO1-1", "Outcome SO1", "NRGT governance score", "score", "latest", "up",
        [WWF], ["MAU", "TSV"], "split", periodicity="biennial", route="kobo_survey",
        baseline=n(MAU=0.79, TSV=0.48), notes="Targets TBD; NRGT baseline 2025/26 (0-1 score)"),
    ind("SO1-1.3", "Outcome SO1", "% women in CBO governance structures (youth and IP shares tracked alongside)", "%", "latest", "up",
        [KT], ["MAU", "TSV"], people=True, target=n(all=50), notes="Baseline W 24-49%, Y 0-29%, IP 0% (2024); target 50%"),
    ind("SO1-1.4", "Outcome SO1", "Grants leveraged for SOK", "EUR", "sum", "up",
        [WWF], ["SOK"], baseline=n(all=0), target=n(all=30000000)),
    ind("SO2-1", "Outcome SO2", "Natural habitat degraded (% of ecosystem)", "% degraded", "latest", "down",
        [WWF], ["MAU", "TSV"], "split", periodicity="annual", route="gis_report",
        baseline=n(MAU=29.7, TSV=24.9), target=n(MAU=20, TSV=14)),
    ind("SO2-2", "Outcome SO2", "Wildlife and forestry crime incidents per year (Mau: logged trees; Tsavo: incidents)", "# incidents", "rolling12", "down",
        [RA, KT], ["MAU", "TSV"], "split",
        baseline=n(MAU=763, TSV=10), target=n(MAU=300, TSV=2),
        notes="Mau also tracks active charcoal kilns (314) and illegal grazing; headline = logged trees"),
    ind("SO2-3", "Outcome SO2", "IMET management effectiveness score", "% score", "latest", "up",
        [WWF], ["MAU", "TSV"], "split", periodicity="biennial", route="kobo_survey",
        baseline=n(MAU=39.88, TSV=46.52), target=n(MAU=70, TSV=70), notes="IMET baseline 2025/26"),
    ind("SO2-4", "Outcome SO2", "Land degradation trend (change in erosion in Tsavo / deforestation in Mau)", "% change", "latest", "down",
        [CI], ["MAU", "TSV"], periodicity="annual", route="gis_report",
        baseline=n(all=0), target=n(all=-25), notes="LDSF + remote sensing; change measured from 2024"),
    ind("SO3-1", "Outcome SO3", "Food Consumption Score (FCS)", "FCS score", "latest", "up",
        [WWF], ["MAU", "TSV"], "split", periodicity="biennial", route="kobo_survey",
        baseline=n(MAU=69.4, TSV=51.0), notes="Targets TBD; FCS baseline 2025/26"),
    ind("SO3-2", "Outcome SO3", "Green jobs created (50% women/youth)", "# jobs", "sum", "up",
        [CI, KT], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=100), target=n(all=300), mix={"women_youth": 0.50}),
    ind("SO3-3", "Outcome SO3", "Investment in green projects (MSMEs / investors)", "EUR", "sum", "up",
        [CI, WWF], ["MAU", "TSV"], baseline=n(all=0), target=n(all=10000000)),
]
# ---------------- Outputs ----------------
R += [
    ind("O1.1-1", "Output O1.1", "CBOs with increased capacity (inclusive governance)", "# CBOs", "sum", "up",
        [KT], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=13), target=n(all=13)),
    ind("O1.1-2", "Output O1.1", "CBO members trained (incl. governance)", "# people", "sum", "up",
        [KT], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=150), target=n(all=300), mix={"women": 0.40}),
    ind("O1.1-3", "Output O1.1", "New CBO members registered", "# members", "sum", "up",
        [KT], ["MAU", "TSV"], people=True, baseline=n(all=0), target=n(all=5000), mix={"women": 0.33}),
    ind("O1.2-1", "Output O1.2", "Platforms established or formalised", "# platforms", "sum", "up",
        [WWF, KT], ["SOK"], baseline=n(all=1), milestone=n(all=3), target=n(all=3),
        notes="Baseline 1 already exists; report NEW platforms"),
    ind("O1.2-2", "Output O1.2", "Coordinated actions undertaken by platforms", "# actions", "sum", "up",
        [WWF, KT], ["SOK"], baseline=n(all=0), milestone=n(all=18), target=n(all=30)),
    ind("O1.2-3", "Output O1.2", "% women in platform meetings (youth and IP shares tracked alongside)", "%", "latest", "up",
        [WWF, KT], ["SOK"], people=True, baseline=n(all=32), target=n(all=33),
        notes="Targets: >33% women, >20% youth, >10% IP; Tsavo baseline 32% women, youth not recorded"),
    ind("O1.3-1", "Output O1.3", "People trained on human rights principles", "# people", "sum", "up",
        [KT, WWF], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=1000), target=n(all=2000)),
    ind("O1.3-2", "Output O1.3", "HR policies, guidelines and tools developed", "# documents", "sum", "up",
        [WWF], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=2), target=n(all=3)),
    ind("O1.3-3", "Output O1.3", "CBOs and associations adopting the ranger code of conduct", "# CBOs/assoc.", "sum", "up",
        [KT, RA], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=15), target=n(all=15)),
    ind("O2.1-1", "Output O2.1", "Ecosystem management plans adopted", "# plans", "sum", "up",
        [WWF], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=2), target=n(all=2)),
    ind("O2.1-2", "Output O2.1", "CBO management plans implemented", "# plans", "sum", "up",
        [KT, RA], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=7), target=n(all=13)),
    ind("O1.1-4", "Output O2.1", "FSTP sub-grant projects developed and implemented", "# projects", "sum", "up",
        [KT, RA, WWF], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=7), target=n(all=13),
        notes="Logframe ref. 1.1.4"),
    ind("O2.2-1", "Output O2.2", "Joint community/government patrol teams (min 15% female)", "# teams", "sum", "up",
        [KT, RA], ["MAU", "TSV"], baseline=n(all=1), milestone=n(all=2), target=n(all=2),
        notes="Baseline 1 already exists; report NEW teams"),
    ind("O2.2-2", "Output O2.2", "Rangers/scouts with improved HWC and crime-response capacity", "# people", "sum", "up",
        [KT, RA], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=90), target=n(all=180)),
    ind("O2.2-3", "Output O2.2", "Outposts established or improved", "# outposts", "sum", "up",
        [RA, KT], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=2), target=n(all=3)),
    ind("O2.2-4", "Output O2.2", "Ranger welfare satisfaction score", "% satisfied", "latest", "up",
        [WWF], ["MAU", "TSV"], people=True, periodicity="annual", route="kobo_survey",
        baseline=n(all=53), milestone=n(all=60), target=n(all=70)),
    ind("O2.3-1", "Output O2.3", "Length of riparian zone restored", "km", "sum", "up",
        [RA], ["MAU"], baseline=n(all=0), milestone=n(all=10), target=n(all=20)),
    ind("O2.3-2", "Output O2.3", "Area of rangeland under restoration", "ha", "sum", "up",
        [CI, KT], ["TSV"], baseline=n(all=0), milestone=n(all=3500), target=n(all=7000)),
    ind("O2.3-3", "Output O2.3", "Area of degraded forest under restoration", "ha", "sum", "up",
        [RA], ["MAU"], baseline=n(all=0), milestone=n(all=350), target=n(all=700)),
    ind("O3.1-1", "Output O3.1", "Agricultural and food value chains strengthened or created", "# value chains", "sum", "up",
        [CI], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=4), target=n(all=4)),
    ind("O3.1-2", "Output O3.1", "People engaged in nature-positive production (50% women/youth)", "# people", "sum", "up",
        [CI], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=12000), target=n(all=24000), mix={"women_youth": 0.50}),
    ind("O3.1-3", "Output O3.1", "Lead farmers implementing sustainable agriculture/livestock practices", "# farmers", "sum", "up",
        [CI], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=300), target=n(all=570), mix={"women_youth": 0.50}),
    ind("O3.1-4", "Output O3.1", "Value chain actors supporting farmers", "# actors", "sum", "up",
        [CI], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=15), target=n(all=30)),
    ind("O3.2-1", "Output O3.2", "People with diversified nature-positive livelihoods (75% women/youth)", "# people", "sum", "up",
        [CI, KT], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=250), target=n(all=500), mix={"women_youth": 0.75}),
    ind("O3.2-2", "Output O3.2", "Enterprises with new market linkages", "# enterprises", "sum", "up",
        [CI], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=3), target=n(all=6)),
    ind("O3.3-1", "Output O3.3", "Nature-based enterprises supported (all women/youth-led)", "# NBEs", "sum", "up",
        [CI, KT], ["MAU", "TSV"], baseline=n(all=0), milestone=n(all=5), target=n(all=9)),
    ind("O3.3-2", "Output O3.3", "Youth and women with new NBE skills", "# people", "sum", "up",
        [CI, KT], ["MAU", "TSV"], people=True, baseline=n(all=0), milestone=n(all=50), target=n(all=100)),
]

CONFIG = {
    "project": "Harmony in Habitat (EU)",
    "start_date": "2025-04-01",      # confirmed by MEL lead, 4 Dec 2026
    "target2026_date": "2026-12-31",
    "milestone_date": "2027-12-31",  # 2027 milestone
    "target_date": "2030-12-31",     # 2030 target
    "youth_definition": "18-35 years",  # confirmed by MEL lead, 4 Dec 2026
    "status_rules": {"on_track": 0.90, "at_risk": 0.60},
    "partners": ["WWF", "KWCA", "TTWCA", "Rhino Ark", "CIFOR-ICRAF"],
}


def main():
    for r in R:   # KWCA and TTWCA report separately in the tracker
        ps = []
        for p in r["partners"]:
            ps += ["KWCA", "TTWCA"] if p == KT else [p]
        r["partners"] = ps
    codes = [r["code"] for r in R]
    assert len(codes) == len(set(codes)), "duplicate indicator codes"
    out = {"config": CONFIG, "indicators": R}
    with open(os.path.join(ROOT, "config", "registry.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    path = os.path.join(ROOT, "config", "registry.csv")   # human-readable copy of the registry
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["indicator_code", "level", "indicator", "unit", "calc", "direction", "scope", "people_disaggregated",
                    "periodicity", "route", "partners", "landscapes",
                    "baseline_all", "baseline_mau", "baseline_tsv",
                    "milestone2027_all", "milestone2027_mau", "milestone2027_tsv",
                    "target2030_all", "target2030_mau", "target2030_tsv", "notes"])
        for r in R:
            b, m, t = r["baseline"], r["milestone"], r["target"]
            w.writerow([r["code"], r["level"], r["name"], r["unit"], r["calc"], r["direction"], r["scope"],
                        "Y" if r["people"] else "N", r["periodicity"], r["route"],
                        "; ".join(r["partners"]), "; ".join(r["landscapes"]),
                        b["all"], b["MAU"], b["TSV"], m["all"], m["MAU"], m["TSV"],
                        t["all"], t["MAU"], t["TSV"], r["notes"]])
    print(f"{len(R)} indicators written")


if __name__ == "__main__":
    main()
