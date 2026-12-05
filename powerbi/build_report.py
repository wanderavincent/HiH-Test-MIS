#!/usr/bin/env python3
"""Writes the HiH Power BI report pages into a Power BI project (PBIR format) and adds the extra measures.

  python build_report.py <path to HiH_MIS.Report folder>

Power BI Desktop must be closed while this runs. Re-running replaces the pages it made.
"""
import hashlib
import json
import os
import re
import shutil
import sys

REPORT = sys.argv[1]
DEF = os.path.join(REPORT, "definition")
MODEL = os.path.join(os.path.dirname(REPORT), os.path.basename(REPORT).replace(".Report", ".SemanticModel"), "definition")
HERE = os.path.dirname(os.path.abspath(__file__))
VC = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.15.0/schema.json"
PG = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
M = "HiH Measures"
W, H = 1280, 720
GREEN, ORANGE, BERRY, AQUA, YELLOW, RED, GREY, BLACK = "#007932", "#F07D00", "#812990", "#009191", "#F5D200", "#DA1D52", "#C4BC8E", "#000000"


def uid(*parts):
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:20]


def lit(v):
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def col(entity, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def mea(prop, entity=M):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def proj(field, display=None):
    k = "Measure" if "Measure" in field else "Column"
    e, p = field[k]["Expression"]["SourceRef"]["Entity"], field[k]["Property"]
    out = {"field": field, "queryRef": f"{e}.{p}", "nativeQueryRef": display or p}
    if display:
        out["displayName"] = display
    return out


def title_obj(text):
    return {"title": [{"properties": {"show": lit(True), "text": lit(text), "fontSize": lit(11), "bold": lit(True)}}]}


def in_filter(entity, prop, values, name):
    return {"name": name, "field": col(entity, prop), "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": prop}}],
                                                       "Values": [[{"Literal": {"Value": f"'{v}'"}}] for v in values]}}}]},
            "howCreated": "User"}


def measure_eq_filter(prop, value, name):
    return {"name": name, "field": mea(prop), "type": "Advanced",
            "filter": {"Version": 2, "From": [{"Name": "h", "Entity": M, "Type": 0}],
                       "Where": [{"Condition": {"Comparison": {"ComparisonKind": 0,
                                                               "Left": {"Measure": {"Expression": {"SourceRef": {"Source": "h"}}, "Property": prop}},
                                                               "Right": {"Literal": {"Value": f"{value}L"}}}}}]},
            "howCreated": "User"}


class Page:
    def __init__(self, key, title):
        self.key, self.title, self.visuals = key, title, []
        self.name = uid("page", key)

    def add(self, vtype, x, y, w, h, roles=None, objects=None, container=None, filters=None, sort=None):
        name = uid(self.key, str(len(self.visuals)), vtype)
        v = {"visualType": vtype}
        if roles:
            v["query"] = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
            if sort:
                v["query"]["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": True}
        objects = dict(objects or {})
        if vtype == "tableEx":
            objects.setdefault("total", [{"properties": {"totals": lit(False)}}])
        if vtype == "pivotTable":
            objects.setdefault("subTotals", [{"properties": {"rowSubtotals": lit(False), "columnSubtotals": lit(False)}}])
        if objects:
            v["objects"] = objects
        if container:
            v["visualContainerObjects"] = container
        v["drillFilterOtherVisuals"] = True
        d = {"$schema": VC, "name": name, "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "height": h, "width": w,
                                                     "tabOrder": len(self.visuals) * 1000}, "visual": v}
        if filters:
            d["filterConfig"] = {"filters": filters}
        self.visuals.append(d)
        return d

    # ---- building blocks
    def text(self, x, y, w, h, runs):
        paras = []
        for line in runs:
            paras.append({"textRuns": [{"value": t, "textStyle": s} for t, s in line]})
        return self.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paras}}]},
                        container={"background": [{"properties": {"show": lit(False)}}]})

    def header(self, subtitle):
        bar = lambda y, h, c: self.add("textbox", 0, y, W, h, objects={"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": " "}]}]}}]},
                                       container={"background": [{"properties": {"show": lit(True), "color": {"solid": {"color": lit(c)}}, "transparency": lit(0)}}]})
        bar(0, 64, BLACK)
        bar(64, 4, GREEN)
        self.text(16, 6, 900, 56, [[("WWF  ", {"fontWeight": "bold", "fontSize": "18pt", "color": "#FFFFFF"}),
                                    ("Harmony in Habitat · " + self.title, {"fontWeight": "bold", "fontSize": "18pt", "color": "#FFFFFF"})],
                                   [(subtitle, {"fontSize": "10pt", "color": "#D9D9D9"})]])

    def slicer(self, x, y, w, h, entity, prop, label, single=False, sync=None):
        # single=False: an empty selection means "latest quarter" / "all", so pages open on current results
        objs = {"data": [{"properties": {"mode": lit("Dropdown")}}],
                "selection": [{"properties": {"strictSingleSelect": lit(single), "singleSelect": lit(sync is not None or single)}}],
                "header": [{"properties": {"show": lit(True), "text": lit(label)}}]}
        d = self.add("slicer", x, y, w, h, roles={"Values": [proj(col(entity, prop))]}, objects=objs)
        if sync:  # keep the same choice on every page
            d["visual"]["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        return d

    def card(self, x, y, w, h, measure, label, color=None):
        objs = {}
        cont = {"title": [{"properties": {"show": lit(False)}}]}
        d = self.add("card", x, y, w, h, roles={"Values": [proj(mea(measure), label)]},
                     objects={"labels": [{"properties": {"fontSize": lit(26), **({"color": {"solid": {"color": lit(color)}}} if color else {})}}],
                              "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10)}}]},
                     container=cont)
        return d

    def std_slicers(self, landscape=True):
        self.slicer(W - (440 if landscape else 230), 76, 210, 56, "Periods", "label", "Results up to", sync="period")
        if landscape:
            self.slicer(W - 220, 76, 205, 56, "LandscapeSel", "Landscape", "Landscape", sync="landscape")


def status_colour_rule(field_ref):
    return [{"properties": {"fontColor": {"solid": {"color": {"expr": mea("Status Colour")}}}},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": field_ref}}]


# ====================================================================== pages
pages = []

# ---------------------------------------------------------------- 1 Overview
p = Page("overview", "Overview")
p.header("Status of the 41 logframe indicators against the plan (baseline → 2026 target → 2027 milestone → 2030 target)")
p.std_slicers()
cw = 236
for k, (m_, lab, c) in enumerate([("Units On Track", "On track or target met", GREEN), ("Units At Risk", "At risk", "#6B5A00"),
                                   ("Units Off Track", "Off track", RED), ("Units Assessed", "Indicators assessed", None),
                                   ("Partners Reported", "Partners reported this quarter", None)]):
    p.card(16 + k * (cw + 10), 140, cw, 100, m_, lab, c)
p.add("clusteredColumnChart", 16, 252, 400, 300,
      roles={"Y": [proj(mea("Units On Track"), "On track / met"), proj(mea("Units At Risk"), "At risk"), proj(mea("Units Off Track"), "Off track")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Units On Track", GREEN), ("Units At Risk", YELLOW), ("Units Off Track", RED))],
               "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Bottom")}}]},
      container=title_obj("Indicators by status (each split indicator counted per landscape)"))
p.add("tableEx", 428, 252, 836, 452,
      roles={"Values": [proj(col("Indicators", "indicator_code"), "Code"), proj(col("Indicators", "indicator"), "Indicator"),
                        proj(mea("Result"), "Result"), proj(mea("Plan Now"), "Plan now"), proj(mea("Target 2030"), "2030 target"),
                        proj(mea("Status"), "Status"), proj(col("Indicators", "mel_status"), "MEL (database)")]},
      objects={"values": status_colour_rule(f"{M}.Status")},
      container=title_obj("Needs attention: off track or at risk"),
      filters=[measure_eq_filter("Attention Flag", 1, "attn")], sort=(col("Indicators", "indicator_code"), "Ascending"))
p.text(16, 560, 400, 150, [[("How to read this", {"fontWeight": "bold", "fontSize": "10pt"})],
                           [("On track = at least 90% of the progress the plan expects by the end of the selected quarter; at risk = 60–89%; "
                             "off track = below 60%. Survey indicators show 'Baseline only' until re-measured. Choose Landscape = Mau or Tsavo "
                             "to see indicators with separate landscape targets.", {"fontSize": "9pt", "color": "#5A5A5A"})]])
pages.append(p)

# ---------------------------------------------------------------- 2 Indicator table
p = Page("iptt", "Indicator table")
p.header("All indicators: result, plan and targets, and what was reported each quarter")
p.std_slicers()
p.slicer(16, 76, 220, 56, "Indicators", "level", "Level", single=False)
p.add("tableEx", 16, 140, 1248, 330,
      roles={"Values": [proj(col("Indicators", "indicator_code"), "Code"), proj(col("Indicators", "indicator"), "Indicator"),
                        proj(col("Indicators", "unit"), "Unit"), proj(col("Indicators", "baseline_text"), "Baseline"),
                        proj(mea("Result"), "Result"), proj(mea("Plan Now"), "Plan now"), proj(mea("Target 2026"), "2026 target"),
                        proj(mea("Milestone 2027"), "2027"), proj(mea("Target 2030"), "2030"), proj(mea("Progress To Target"), "% of 2030"),
                        proj(mea("Status"), "Status"), proj(mea("Note"), "Note")]},
      objects={"values": status_colour_rule(f"{M}.Status")},
      container=title_obj("Indicator performance (Landscape = All shows project totals; split indicators show by landscape)"),
      sort=(col("Indicators", "indicator_code"), "Ascending"))
p.add("pivotTable", 16, 480, 1248, 228,
      roles={"Rows": [proj(col("Indicators", "indicator_code"), "Code")], "Columns": [proj(col("Periods", "short"), "Quarter")],
             "Values": [proj(mea("Reported In Quarter"), "Reported")]},
      container=title_obj("Reported each quarter (tracker entries; Year 1 is the opening balance)"))
pages.append(p)

# ---------------------------------------------------------------- 3 Mau and Tsavo
p = Page("landscapes", "Mau and Tsavo")
p.header("Results by landscape (Mau green, Tsavo orange); entries recorded as SOK-wide count in neither")
p.std_slicers(landscape=False)
p.add("clusteredBarChart", 16, 140, 620, 568,
      roles={"Category": [proj(col("Indicators", "indicator_code"), "Indicator")], "Series": [proj(col("Progress", "landscape"), "Landscape")],
             "Y": [proj(mea("Result By Landscape"), "Result")]},
      objects={"labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}],
               "dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}},
                              "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0,
                                  "Left": {"Column": {"Expression": {"SourceRef": {"Entity": "Progress"}}, "Property": "landscape"}},
                                  "Right": {"Literal": {"Value": f"'{v}'"}}}}}]}} for v, c in (("MAU", GREEN), ("TSV", ORANGE))]},
      container=title_obj("Counts by landscape, cumulative to the selected quarter"),
      filters=[in_filter("Progress", "landscape", ["MAU", "TSV"], "lsf"), in_filter("Indicators", "calc", ["sum", "rolling12"], "calcf")])
p.add("tableEx", 648, 140, 616, 568,
      roles={"Values": [proj(col("Indicators", "indicator_code"), "Code"), proj(col("Indicators", "indicator"), "Indicator"),
                        proj(mea("Mau Value"), "Mau"), proj(mea("Mau Status"), "Mau status"),
                        proj(mea("Tsavo Value"), "Tsavo"), proj(mea("Tsavo Status"), "Tsavo status")]},
      objects={"columnWidth": [
                   {"properties": {"value": lit(w)}, "selector": {"metadata": f}} for f, w in
                   (("Indicators.indicator", 190), ("HiH Measures.Mau Status", 95), ("HiH Measures.Tsavo Status", 95))],
               "columnHeaders": [{"properties": {"wordWrap": lit(True)}}], "values": [{"properties": {"wordWrap": lit(True)}}]},
      container=title_obj("Indicators with separate Mau and Tsavo targets"),
      filters=[in_filter("Indicators", "scope", ["split"], "scf")], sort=(col("Indicators", "indicator_code"), "Ascending"))
pages.append(p)

# ---------------------------------------------------------------- 4 Women, men and youth
p = Page("people", "Women, men and youth")
p.header("Participations by sex and youth (18–35), cumulative; 'Not split' = entered without a women/men breakdown")
p.std_slicers()
pf = [in_filter("Indicators", "people", ["Y"], "pplf"), in_filter("Indicators", "calc", ["sum"], "calcf")]
p.add("hundredPercentStackedBarChart", 16, 140, 620, 568,
      roles={"Category": [proj(col("Indicators", "indicator_code"), "Indicator")],
             "Y": [proj(mea("Women"), "Women"), proj(mea("Men"), "Men"), proj(mea("Not Split"), "Not split")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Women", BERRY), ("Men", AQUA), ("Not Split", GREY))],
               "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]},
      container=title_obj("Women / men"), filters=pf)
p.add("clusteredBarChart", 648, 140, 616, 340,
      roles={"Category": [proj(col("Indicators", "indicator_code"), "Indicator")], "Y": [proj(mea("Youth Share"), "Youth share")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit("#9A681C")}}}}], "labels": [{"properties": {"show": lit(True)}}]},
      container=title_obj("Youth share of participants"), filters=pf)
p.add("tableEx", 648, 490, 616, 218,
      roles={"Values": [proj(col("Indicators", "indicator_code"), "Code"), proj(mea("Participants"), "Participants"),
                        proj(mea("Women"), "Women"), proj(mea("Men"), "Men"), proj(mea("Youth"), "Youth"),
                        proj(mea("Sex Split Coverage"), "Split by sex")]},
      container=title_obj("Numbers"), filters=pf, sort=(col("Indicators", "indicator_code"), "Ascending"))
pages.append(p)

# ---------------------------------------------------------------- 5 Partners
p = Page("partners", "Partners")
p.header("Who reported what, and when")
p.slicer(W - 230, 76, 215, 56, "Entries", "partner", "Partner", single=False)
p.add("pivotTable", 16, 140, 620, 250,
      roles={"Rows": [proj(col("Reporting", "partner"), "Partner")], "Columns": [proj(col("Periods", "short"), "Quarter")],
             "Values": [proj(mea("Entries Reported"), "Entries"), proj(mea("Entries With MoV"), "With MoV")]},
      container=title_obj("Tracker entries by partner and quarter"))
p.add("clusteredBarChart", 648, 140, 616, 250,
      roles={"Category": [proj(col("Entries", "partner"), "Partner")], "Y": [proj(mea("Entries Count"), "Entries")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(GREEN)}}}}], "labels": [{"properties": {"show": lit(True)}}]},
      container=title_obj("All entries by partner"))
p.add("tableEx", 16, 400, 1248, 308,
      roles={"Values": [proj(col("Entries", "partner"), "Partner"), proj(col("Entries", "period"), "Quarter"),
                        proj(col("Entries", "indicator_code"), "Indicator"), proj(col("Entries", "landscape"), "Landscape"),
                        proj(col("Entries", "description"), "Activity / result"), proj(col("Entries", "value"), "Value"),
                        proj(col("Entries", "women"), "Women"), proj(col("Entries", "men"), "Men"), proj(col("Entries", "youth"), "Youth"),
                        proj(col("Entries", "mov_link"), "MoV link"), proj(col("Entries", "checks"), "To fix")]},
      container=title_obj("Entries (filter by partner above)"), sort=(col("Entries", "period"), "Descending"))
pages.append(p)

# ---------------------------------------------------------------- 6 Data quality
p = Page("quality", "Data quality")
p.header("What to follow up with partners before the quarterly report")
p.slicer(W - 230, 76, 215, 56, "DataChecks", "kind", "Type of check", single=False)
p.card(16, 140, 300, 100, "Open Checks", "Open checks", RED)
p.card(326, 140, 300, 100, "MoV Linked Share", "Entries with a MoV link")
p.add("clusteredBarChart", 16, 250, 610, 458,
      roles={"Category": [proj(col("DataChecks", "issue"), "Issue")], "Y": [proj(mea("Open Checks"), "Checks")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(ORANGE)}}}}], "labels": [{"properties": {"show": lit(True)}}]},
      container=title_obj("Checks by issue"), sort=(mea("Open Checks"), "Descending"))
p.add("tableEx", 636, 140, 628, 568,
      roles={"Values": [proj(col("DataChecks", "kind"), "Type"), proj(col("DataChecks", "partner"), "Partner"),
                        proj(col("DataChecks", "period"), "Quarter"), proj(col("DataChecks", "indicator_code"), "Indicator"),
                        proj(col("DataChecks", "item"), "Item"), proj(col("DataChecks", "issue"), "Issue")]},
      container=title_obj("Checks to follow up"))
pages.append(p)

# ---------------------------------------------------------------- 7 Indicator trend
p = Page("trend", "Indicator trend")
p.header("One indicator over time against the plan line")
sl = p.slicer(16, 76, 300, 56, "Indicators", "indicator_code", "Indicator", single=True)
sl["visual"]["objects"]["general"] = [{"properties": {"filter": {"filter": in_filter("Indicators", "indicator_code", ["O1.1-1"], "x")["filter"]}}}]
p.slicer(W - 220, 76, 205, 56, "LandscapeSel", "Landscape", "Landscape", sync="landscape")
p.add("lineChart", 16, 140, 840, 568,
      roles={"Category": [proj(col("Periods", "short"), "Quarter")], "Y": [proj(mea("Trend Result"), "Result"), proj(mea("Trend Plan"), "Plan")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Trend Result", BLACK), ("Trend Plan", GREEN))],
               "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]},
      container=title_obj("Result and plan by quarter (pick one indicator; split indicators: pick Mau or Tsavo)"),
      sort=(col("Periods", "short"), "Ascending"))
p.add("tableEx", 868, 140, 396, 568,
      roles={"Values": [proj(col("Entries", "period"), "Quarter"), proj(col("Entries", "partner"), "Partner"),
                        proj(col("Entries", "description"), "Activity / result"), proj(col("Entries", "value"), "Value")]},
      container=title_obj("Entries behind it"), sort=(col("Entries", "period"), "Descending"))
pages.append(p)

# ====================================================================== write pages
pdir = os.path.join(DEF, "pages")
for d in os.listdir(pdir):
    full = os.path.join(pdir, d)
    if os.path.isdir(full):   # deleting may be blocked: move old pages aside instead
        bin_ = os.path.join(os.path.dirname(os.path.dirname(REPORT)), "_to_delete")
        os.makedirs(bin_, exist_ok=True)
        dest = os.path.join(bin_, d)
        k = 1
        while os.path.exists(dest):
            dest = os.path.join(bin_, f"{d}_{k}")
            k += 1
        os.rename(full, dest)
for p in pages:
    d = os.path.join(pdir, p.name)
    os.makedirs(os.path.join(d, "visuals"))
    json.dump({"$schema": PG, "name": p.name, "displayName": p.title, "displayOption": "FitToPage", "height": H, "width": W,
               "objects": {"background": [{"properties": {"color": {"solid": {"color": lit("#F5F5F3")}}, "transparency": lit(0)}}]}},
              open(os.path.join(d, "page.json"), "w"), indent=2)
    for v in p.visuals:
        vd = os.path.join(d, "visuals", v["name"])
        os.makedirs(vd)
        json.dump(v, open(os.path.join(vd, "visual.json"), "w"), indent=2)
json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
           "pageOrder": [p.name for p in pages], "activePageName": pages[0].name},
          open(os.path.join(pdir, "pages.json"), "w"), indent=2)

# ====================================================================== theme (WWF)
rep = json.load(open(os.path.join(DEF, "report.json")))
rr = os.path.join(REPORT, "StaticResources", "RegisteredResources")
os.makedirs(rr, exist_ok=True)
theme = json.load(open(os.path.join(HERE, "HiH_theme.json")))
theme.pop("visualStyles", None)
json.dump(theme, open(os.path.join(rr, "HiH_theme.json"), "w"), indent=2)
base = rep["themeCollection"]["baseTheme"]
rep["themeCollection"]["customTheme"] = {"name": "HiH_theme.json", "reportVersionAtImport": base.get("reportVersionAtImport"),
                                         "type": "RegisteredResources"}
rep["resourcePackages"] = [r for r in rep.get("resourcePackages", []) if r["name"] != "RegisteredResources"] + \
    [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "HiH_theme.json", "path": "HiH_theme.json", "type": "CustomTheme"}]}]
json.dump(rep, open(os.path.join(DEF, "report.json"), "w"), indent=2)

# ====================================================================== extra measures
EXTRA = {
    "Attention Flag": 'IF ( [Status Code] IN { "off_track", "at_risk" }, 1 )',
    "Participants": 'VAR p = [Selected Period] VAR l = [Selected Landscape] RETURN CALCULATE ( MAX ( Progress[entries_value] ), Progress[period] = p, Progress[landscape] = l, REMOVEFILTERS ( Periods ) )',
    "Not Split": 'VAR t = [Participants] RETURN IF ( ISBLANK ( t ), BLANK (), MAX ( 0, t - [Women] - [Men] ) )',
    "Youth Share": 'DIVIDE ( [Youth], [Participants] )',
    "Result By Landscape": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[entries_value] ), Progress[period] = p, REMOVEFILTERS ( Periods ) )',
    "Mau Value": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[period] = p, Progress[landscape] = "MAU", REMOVEFILTERS ( Periods ) )',
    "Tsavo Value": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[period] = p, Progress[landscape] = "TSV", REMOVEFILTERS ( Periods ) )',
    "Mau Status": 'VAR p = [Selected Period] RETURN CALCULATE ( SELECTEDVALUE ( Progress[status_label] ), Progress[period] = p, Progress[landscape] = "MAU", REMOVEFILTERS ( Periods ) )',
    "Tsavo Status": 'VAR p = [Selected Period] RETURN CALCULATE ( SELECTEDVALUE ( Progress[status_label] ), Progress[period] = p, Progress[landscape] = "TSV", REMOVEFILTERS ( Periods ) )',
    "Entries Reported": 'SUM ( Reporting[entries] )',
    "Entries With MoV": 'SUM ( Reporting[with_mov] )',
    "Trend Result": 'VAR l = [Selected Landscape] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[landscape] = l )',
    "Trend Plan": 'VAR l = [Selected Landscape] RETURN CALCULATE ( MAX ( Progress[expected] ), Progress[landscape] = l )',
}
FMT = {"Youth Share": "0%", "Participants": "#,0", "Not Split": "#,0", "Result By Landscape": "#,0.##", "Mau Value": "#,0.##",
       "Tsavo Value": "#,0.##", "Entries Reported": "0", "Entries With MoV": "0", "Trend Result": "#,0.##", "Trend Plan": "#,0.##"}
tp = os.path.join(MODEL, "tables", f"{M}.tmdl")
t = open(tp, encoding="utf-8").read()
for name, expr in EXTRA.items():
    t = re.sub(r"\n\tmeasure '" + re.escape(name) + r"' = .*?(?=\n\t(?:measure|column|partition|annotation)\b)", "", t, flags=re.S)
    block = f"\tmeasure '{name}' = {expr}\n" + (f"\t\tformatString: {FMT[name]}\n" if name in FMT else "") + "\n"
    t = t.replace("\n\tcolumn ", "\n" + block + "\tcolumn ", 1)
open(tp, "w", encoding="utf-8").write(t)
print(f"{len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals, {len(EXTRA)} measures")
