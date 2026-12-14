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
SAND, NEUTRAL_BAR, OCHRE = "#C4BC8E", "#555552", "#9A681C"   # Year 1 / SOK-wide; partners (neutral, no landscape colour); youth
HEAD_BG, BAND_BG, GRID = "#ECEBE4", "#FAFAF8", "#E6E6E3"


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
        self.key, self.title, self.visuals, self.no_filter = key, title, [], []
        self.name = uid("page", key)

    def add(self, vtype, x, y, w, h, roles=None, objects=None, container=None, filters=None, sort=None):
        name = uid(self.key, str(len(self.visuals)), vtype)
        v = {"visualType": vtype}
        if roles:
            v["query"] = {"queryState": {r: {"projections": ps} for r, ps in roles.items()}}
            if sort:
                v["query"]["sortDefinition"] = {"sort": [{"field": sort[0], "direction": sort[1]}], "isDefaultSort": True}
        objects = dict(objects or {})
        if vtype in ("tableEx", "pivotTable"):   # editorial table look, same as the web MIS
            objects["columnHeaders"] = [{"properties": {"backColor": {"solid": {"color": lit(HEAD_BG)}}, "fontColor": {"solid": {"color": lit(BLACK)}},
                                                        "bold": lit(True), "wordWrap": lit(True)}}] + objects.get("columnHeaders", [])
            objects["values"] = [{"properties": {"backColorPrimary": {"solid": {"color": lit("#FFFFFF")}}, "backColorSecondary": {"solid": {"color": lit(BAND_BG)}}}}] + objects.get("values", [])
            objects.setdefault("grid", [{"properties": {"gridHorizontal": lit(True), "gridHorizontalColor": {"solid": {"color": lit(GRID)}}, "gridVertical": lit(False)}}])
        if vtype == "pivotTable":
            objects.setdefault("rowHeaders", [{"properties": {"backColor": {"solid": {"color": lit("#FFFFFF")}}}}])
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

    def bar_at(self, x, y, w, h, colour):
        return self.add("textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": " "}]}]}}]},
                        container={"background": [{"properties": {"show": lit(True), "color": {"solid": {"color": lit(colour)}}, "transparency": lit(0)}}]})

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
                "selection": [{"properties": {"strictSingleSelect": lit(single), "singleSelect": lit(sync in ("period", "landscape") or single)}}],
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
        self.period_slicer = self.slicer(W - (440 if landscape else 230), 76, 210, 56, "Periods", "label", "Results up to", sync="period")
        if landscape:
            self.slicer(W - 220, 76, 205, 56, "LandscapeSel", "Landscape", "Landscape", sync="landscape")


def partner_slicer(page, x):
    """Partner slicer on the Partners table (filters Reporting, Entries and DataChecks); hides the Year 1 pseudo-partner."""
    d = page.slicer(x, 76, 215, 56, "Partners", "partner", "Partner", sync="partner")
    d["filterConfig"] = {"filters": [in_filter("Partners", "is_partner", ["Y"], "isp")]}
    return d


def status_colour_rule(field_ref):
    """Status as a soft pill: light fill + dark ink (same colours as the web MIS chips)."""
    return [{"properties": {"backColor": {"solid": {"color": {"expr": mea("Status Fill")}}},
                            "fontColor": {"solid": {"color": {"expr": mea("Status Ink")}}}},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": field_ref}}]


def data_bars(field_ref, color=GREEN):
    """Goes under objects['columnFormatting'] (the format Power BI itself saves)."""
    return [{"properties": {"dataBars": {"positiveColor": {"solid": {"color": lit(color)}}, "negativeColor": {"solid": {"color": lit(RED)}},
                                         "axisColor": {"solid": {"color": lit(GRID)}}, "reverseDirection": lit(False), "hideText": lit(False),
                                         "totalMatchingOption": {"expr": {"Literal": {"Value": "1L"}}}}},
             "selector": {"metadata": field_ref}}]


def gradient(measure, lo="#FFFFFF", hi="#8F8B80"):
    """Heatmap fill for one matrix value (white = nothing, darker = more)."""
    L = lambda v: {"Literal": {"Value": f"'{v}'"}}
    return [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": mea(measure), "FillRule": {"linearGradient2": {
        "min": {"color": L(lo)}, "max": {"color": L(hi)}, "nullColoringStrategy": {"strategy": L("asZero")}}}}}}}}},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{M}.{measure}"}}]



# ====================================================================== pages
pages = []

# ---------------------------------------------------------------- 1 Overview
p = Page("overview", "Overview")
p.header("Status of the 41 logframe indicators against the plan (baseline → 2026 target → 2027 milestone → 2030 target)")
p.std_slicers()
cw = 199
for k, (m_, lab, c, strip) in enumerate([("Units On Track", "On track or target met", GREEN, GREEN), ("Units At Risk", "At risk", "#6B5A00", YELLOW),
                                         ("Units Off Track", "Off track", RED, RED), ("Units Assessed", "Indicators assessed", None, BLACK),
                                         ("Partners Reported", "Partners reported this quarter", None, BLACK),
                                         ("MoV Linked Share", "Tracker entries with a MoV link", "MoV", BLACK)]):
    x = 16 + k * (cw + 10)
    p.bar_at(x, 140, cw, 4, strip)
    d = p.card(x, 144, cw, 96, m_, lab, None if c == "MoV" else c)
    if c == "MoV":   # red below 80%, green at or above
        d["visual"]["objects"]["labels"][0]["properties"]["color"] = {"solid": {"color": {"expr": mea("MoV Colour")}}}
p.add("clusteredColumnChart", 16, 252, 400, 380,
      roles={"Y": [proj(mea("Units On Track"), "On track / met"), proj(mea("Units At Risk"), "At risk"), proj(mea("Units Off Track"), "Off track")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Units On Track", GREEN), ("Units At Risk", YELLOW), ("Units Off Track", RED))],
               "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Bottom")}}]},
      container=title_obj("Indicators by status (each split indicator counted per landscape)"))
p.add("tableEx", 428, 252, 836, 452,
      roles={"Values": [proj(col("Indicators", "indicator_code"), "Code"), proj(col("Indicators", "indicator"), "Indicator"),
                        proj(mea("Result"), "Result"), proj(mea("Plan Now"), "Plan now"), proj(mea("Target 2030"), "2030 target"),
                        proj(mea("Attention Status"), "Status"), proj(col("Indicators", "mel_status"), "MEL (database)")]},
      objects={"values": status_colour_rule(f"{M}.Attention Status")},
      container=title_obj("Needs attention: off track or at risk (split indicators: worst of Mau and Tsavo) · MEL notes: Indicator trend page"),
      filters=[measure_eq_filter("Attention Flag", 1, "attn")], sort=(col("Indicators", "indicator_code"), "Ascending"))
p.text(16, 640, 400, 64, [[("On track ≥ 90% of the progress the plan expects by now · at risk 60–89% · off track below 60%. "
                            "Survey indicators show 'Baseline only' until re-measured.", {"fontSize": "8pt", "color": "#5A5A5A"})]])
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
      objects={"values": status_colour_rule(f"{M}.Status"), "columnFormatting": data_bars(f"{M}.Progress To Target")},
      container=title_obj("Indicator performance (Landscape = All shows project totals; split indicators show by landscape)"),
      sort=(col("Indicators", "indicator_code"), "Ascending"))
p.add("pivotTable", 16, 480, 1248, 228,
      roles={"Rows": [proj(col("Indicators", "indicator_code"), "Code")], "Columns": [proj(col("Periods", "short"), "Quarter")],
             "Values": [proj(mea("Reported In Quarter"), "Reported")]},
      container=title_obj("Reported each quarter (all quarters; follows Landscape; Year 1 is the opening balance)"))
p.no_filter.append((p.period_slicer, p.visuals[-1]))
pages.append(p)

# ---------------------------------------------------------------- 3 Mau and Tsavo
p = Page("landscapes", "Mau and Tsavo")
p.header("Results by landscape: Mau green, Tsavo orange, Year 1 opening balance / SOK-wide sand")
p.std_slicers(landscape=False)
p.add("clusteredBarChart", 16, 140, 620, 568,
      roles={"Category": [proj(col("Indicators", "indicator_code"), "Indicator")],
             "Y": [proj(mea("Mau Value"), "Mau"), proj(mea("Tsavo Value"), "Tsavo"), proj(mea("Unallocated Value"), "Year 1 / SOK-wide")]},
      objects={"labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}],
               "dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Mau Value", GREEN), ("Tsavo Value", ORANGE), ("Unallocated Value", SAND))]},
      container=title_obj("Counts by landscape, cumulative to the selected quarter (the three bars add up to the project total)"),
      filters=[in_filter("Indicators", "calc", ["sum"], "calcf")])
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
p.add("hundredPercentStackedBarChart", 16, 140, 620, 330,
      roles={"Category": [proj(col("Indicators", "indicator_code"), "Indicator")],
             "Y": [proj(mea("Women"), "Women"), proj(mea("Men"), "Men"), proj(mea("Not Split"), "Year 2, not split"),
                   proj(mea("Year 1 No Split"), "Year 1 (no split reported)")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Women", BERRY), ("Men", AQUA), ("Not Split", GREY), ("Year 1 No Split", "#8C8C8C"))],
               "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]},
      container=title_obj("Women / men"), filters=pf)
p.add("clusteredBarChart", 648, 140, 616, 330,
      roles={"Category": [proj(col("Indicators", "indicator_code"), "Indicator")], "Y": [proj(mea("Youth Share"), "Youth share")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit("#9A681C")}}}}], "labels": [{"properties": {"show": lit(True)}}]},
      container=title_obj("Youth share of participants"), filters=pf)
p.add("tableEx", 16, 480, 1248, 228,
      roles={"Values": [proj(col("Indicators", "indicator_code"), "Code"), proj(mea("Participants"), "Participants"),
                        proj(mea("Women"), "Women"), proj(mea("Men"), "Men"), proj(mea("Youth"), "Youth"),
                        proj(mea("Year 1 No Split"), "Year 1 (no split)"), proj(mea("Sex Split Coverage"), "Split by sex (Year 2)"),
                        proj(mea("Women Share"), "Women share"), proj(mea("Women Target"), "Women target (logframe)"),
                        proj(mea("Women And Youth Target"), "Women + youth target")]},
      objects={"values": [{"properties": {"fontColor": {"solid": {"color": {"expr": mea("Women Target Colour")}}}},
                           "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{M}.Women Share"}}]},
      container=title_obj("Numbers"), filters=pf, sort=(col("Indicators", "indicator_code"), "Ascending"))
pages.append(p)

# ---------------------------------------------------------------- 5 Partners
p = Page("partners", "Partners")
p.header("Who reported what, and when")
partner_slicer(p, W - 230)
p.add("pivotTable", 16, 140, 620, 250,
      roles={"Rows": [proj(col("Partners", "partner"), "Partner")], "Columns": [proj(col("Periods", "short"), "Quarter")],
             "Values": [proj(mea("Entries Reported"), "Entries"), proj(mea("Entries With MoV"), "With MoV"),
                        proj(mea("Issues Flagged"), "Issues")]},
      objects={"values": gradient("Entries Reported")},
      container=title_obj("Tracker entries by partner and quarter (darker = more entries; white = nothing received)"),
      filters=[in_filter("Partners", "is_partner", ["Y"], "isp")])
p.add("clusteredBarChart", 648, 140, 616, 250,
      roles={"Category": [proj(col("Partners", "partner"), "Partner")], "Y": [proj(mea("Entries Count"), "Entries")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(NEUTRAL_BAR)}}}}], "labels": [{"properties": {"show": lit(True)}}]},
      container=title_obj("All entries by partner"), filters=[in_filter("Partners", "is_partner", ["Y"], "isp")])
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
partner_slicer(p, W - 460)
p.card(16, 140, 300, 100, "Open Checks", "Open checks", RED)
p.card(326, 140, 300, 100, "MoV Linked Share", "Tracker and database entries with a MoV link")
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
sl["filterConfig"] = {"filters": [in_filter("Indicators", "calc", ["sum", "rolling12", "latest"], "calcf")]}  # drops OTHER
p.slicer(W - 220, 76, 205, 56, "LandscapeSel", "Landscape", "Landscape", sync="landscape")
p.add("lineClusteredColumnComboChart", 16, 140, 840, 568,
      roles={"Category": [proj(col("Periods", "short"), "Quarter")], "Y": [proj(mea("Trend Quarterly"), "Reported in the quarter")],
             "Y2": [proj(mea("Trend Result"), "Result (cumulative)"), proj(mea("Trend Plan"), "Plan")]},
      objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit(SAND)}}}}] +
                            [{"properties": {"fill": {"solid": {"color": lit(c)}}}, "selector": {"metadata": f"{M}.{m_}"}}
                             for m_, c in (("Trend Quarterly", SAND), ("Trend Result", BLACK), ("Trend Plan", GREEN))],
               "lineStyles": [{"properties": {"showMarker": lit(True), "lineChartType": lit("straight")}},
                              {"properties": {"strokeLineStyle": lit("dashed"), "showMarker": lit(False)}, "selector": {"metadata": f"{M}.Trend Plan"}}],
               "valueAxis": [{"properties": {"secShow": lit(False)}}],   # one shared axis: bars and lines are the same unit
               "labels": [{"properties": {"show": lit(True)}}], "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}]},
      container=title_obj("Result and plan by quarter; bars = what was reported in each quarter (count indicators only). Split indicators: pick Mau or Tsavo"),
      sort=(col("Periods", "short"), "Ascending"))
p.add("tableEx", 868, 140, 396, 200,
      roles={"Values": [proj(col("Indicators", "mel_status"), "MEL status"), proj(mea("MoV Linked Share"), "MoV linked"),
                        proj(col("Indicators", "mel_notes"), "MEL notes (database)")]},
      objects={"values": [{"properties": {"wordWrap": lit(True)}}],
               "columnWidth": [{"properties": {"value": lit(w)}, "selector": {"metadata": f}} for f, w in
                               (("Indicators.mel_status", 70), (f"{M}.MoV Linked Share", 60), ("Indicators.mel_notes", 230))]},
      container=title_obj("What the MEL database says"))
p.add("tableEx", 868, 350, 396, 358,
      roles={"Values": [proj(col("Entries", "period"), "Quarter"), proj(col("Entries", "partner"), "Partner"),
                        proj(col("Entries", "description"), "Activity / result"), proj(col("Entries", "value"), "Value")]},
      container=title_obj("Entries behind it (follows Landscape)"), sort=(col("Entries", "period"), "Descending"),
      filters=[measure_eq_filter("Entry In Landscape", 1, "inl")])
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
    pj = {"$schema": PG, "name": p.name, "displayName": p.title, "displayOption": "FitToPage", "height": H, "width": W,
          "objects": {"background": [{"properties": {"color": {"solid": {"color": lit("#F5F5F3")}}, "transparency": lit(0)}}]}}
    json.dump(pj, open(os.path.join(d, "page.json"), "w"), indent=2)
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

# ====================================================================== model: measures
ATT = '{ "off_track", "at_risk" }'
UNITS = ('VAR p = [Selected Period] VAR l = [Selected Landscape] RETURN COUNTROWS ( FILTER ( Progress, Progress[period] = p && {cond} '
         '&& IF ( l = "ALL", Progress[landscape] = "ALL" || RELATED ( Indicators[scope] ) = "split", Progress[landscape] = l ) ) ) + 0')
NOT_Y1 = 'Entries[source] <> "Year 1 report"'
MEASURES = {
    # status counts follow the Landscape slicer (All = combined indicators + split indicators per landscape)
    "Units On Track": UNITS.format(cond='Progress[status] IN { "on_track", "target_met" }'),
    "Units At Risk": UNITS.format(cond='Progress[status] = "at_risk"'),
    "Units Off Track": UNITS.format(cond='Progress[status] = "off_track"'),
    # under All, a split indicator needs attention if Mau or Tsavo is off track / at risk
    "Attention Flag": ('VAR p = [Selected Period] VAR l = [Selected Landscape] VAR isSplit = SELECTEDVALUE ( Indicators[scope] ) = "split" '
                       'RETURN IF ( l = "ALL" && isSplit, IF ( CALCULATE ( COUNTROWS ( Progress ), Progress[period] = p, '
                       'Progress[landscape] IN { "MAU", "TSV" }, Progress[status] IN ' + ATT + ', REMOVEFILTERS ( Periods ) ) > 0, 1 ), '
                       'IF ( [Status Code] IN ' + ATT + ', 1 ) )'),
    "Attention Status": ('VAR l = [Selected Landscape] RETURN IF ( l = "ALL" && SELECTEDVALUE ( Indicators[scope] ) = "split", '
                         '"Mau: " & COALESCE ( [Mau Status], "-" ) & " / Tsavo: " & COALESCE ( [Tsavo Status], "-" ), [Status] )'),
    # entries: landscape-aware, and MoV share without the Year 1 report rows
    "Reported In Quarter": 'VAR l = [Selected Landscape] RETURN IF ( l = "ALL", SUM ( Entries[value] ), CALCULATE ( SUM ( Entries[value] ), Entries[landscape] = l ) )',
    "Entry In Landscape": 'VAR l = [Selected Landscape] RETURN IF ( l = "ALL" || SELECTEDVALUE ( Entries[landscape] ) = l, 1 )',
    "MoV Linked Share": f'DIVIDE ( CALCULATE ( COUNTROWS ( Entries ), Entries[mov_link] <> "", {NOT_Y1} ) + 0, CALCULATE ( COUNTROWS ( Entries ), {NOT_Y1} ) )',
    "Issues Flagged": 'SUM ( Reporting[issues] )',
    # people: Year 1 opening balance has no women/men split, keep it apart from Year 2 'not split'
    "Year 1 No Split": ('VAR p = [Selected Period] VAR ps = CALCULATE ( MAX ( Periods[sort] ), Periods[period] = p, REMOVEFILTERS ( Periods ) ) '
                        'RETURN IF ( [Selected Landscape] = "ALL", CALCULATE ( SUM ( Entries[value] ) - SUM ( Entries[women] ) - SUM ( Entries[men] ), '
                        'Entries[source] = "Year 1 report", Periods[sort] <= ps, REMOVEFILTERS ( Periods ) ) )'),
    "Participants": 'VAR p = [Selected Period] VAR l = [Selected Landscape] RETURN CALCULATE ( MAX ( Progress[entries_value] ), Progress[period] = p, Progress[landscape] = l, REMOVEFILTERS ( Periods ) )',
    "Not Split": 'VAR t = [Participants] RETURN IF ( ISBLANK ( t ), BLANK (), MAX ( 0, t - [Women] - [Men] - [Year 1 No Split] ) )',
    "Youth Share": 'DIVIDE ( [Youth], [Participants] )',
    # landscape chart: verified value (database wins), so O2.3-1 shows
    "Result By Landscape": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[period] = p, REMOVEFILTERS ( Periods ) )',
    "Mau Value": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[period] = p, Progress[landscape] = "MAU", REMOVEFILTERS ( Periods ) )',
    "Tsavo Value": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[period] = p, Progress[landscape] = "TSV", REMOVEFILTERS ( Periods ) )',
    "Mau Status": 'VAR p = [Selected Period] RETURN CALCULATE ( SELECTEDVALUE ( Progress[status_label] ), Progress[period] = p, Progress[landscape] = "MAU", REMOVEFILTERS ( Periods ) )',
    "Tsavo Status": 'VAR p = [Selected Period] RETURN CALCULATE ( SELECTEDVALUE ( Progress[status_label] ), Progress[period] = p, Progress[landscape] = "TSV", REMOVEFILTERS ( Periods ) )',
    "Entries Reported": 'SUM ( Reporting[entries] )',
    "Entries With MoV": 'SUM ( Reporting[with_mov] )',
    "Trend Result": 'VAR l = [Selected Landscape] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[landscape] = l )',
    "Trend Plan": 'VAR l = [Selected Landscape] RETURN CALCULATE ( MAX ( Progress[expected] ), Progress[landscape] = l )',
    "Trend Quarterly": 'IF ( SELECTEDVALUE ( Indicators[calc] ) IN { "sum", "rolling12" }, [Reported In Quarter] )',
    # status pills (soft fill + dark ink), same colours as the web MIS
    "Status Fill": 'SWITCH ( [Status Code], "target_met", "#E1EFE5", "on_track", "#E1EFE5", "at_risk", "#FDF6C8", "off_track", "#FBE3EA", "#EFEDE3" )',
    "Status Ink": 'SWITCH ( [Status Code], "target_met", "#00561F", "on_track", "#00561F", "at_risk", "#6B5A00", "off_track", "#A3123B", "#5A5A5A" )',
    "MoV Colour": 'IF ( [MoV Linked Share] >= 0.8, "#00561F", "#A3123B" )',
    "MEL Notes": 'SELECTEDVALUE ( Indicators[mel_notes] )',
    # Mau and Tsavo page: the part of the project total that is in neither landscape (Year 1 opening balance, SOK-wide work)
    "Project Total Value": 'VAR p = [Selected Period] RETURN CALCULATE ( MAX ( Progress[value] ), Progress[period] = p, Progress[landscape] = "ALL", REMOVEFILTERS ( Periods ) )',
    "Unallocated Value": 'VAR m = [Mau Value] VAR t = [Tsavo Value] VAR u = [Project Total Value] - m - t RETURN IF ( ISBLANK ( m ) && ISBLANK ( t ), BLANK (), IF ( u > 0, u ) )',
    # women / youth participation targets from the logframe (registry 'mix')
    "Women Target": 'MAX ( Indicators[women_target] )',
    "Women And Youth Target": 'MAX ( Indicators[women_youth_target] )',
    "Women Target Colour": 'VAR t = [Women Target] VAR s = [Women Share] RETURN IF ( ISBLANK ( t ) || ISBLANK ( s ), "#000000", IF ( s >= t, "#00561F", "#A3123B" ) )',
}
FMT = {"Youth Share": "0%", "Participants": "#,0", "Not Split": "#,0", "Year 1 No Split": "#,0", "Result By Landscape": "#,0.##",
       "Mau Value": "#,0.##", "Tsavo Value": "#,0.##", "Entries Reported": "0", "Entries With MoV": "0", "Issues Flagged": "0",
       "Trend Result": "#,0.##", "Trend Plan": "#,0.##", "Units On Track": "0", "Units At Risk": "0", "Units Off Track": "0",
       "Reported In Quarter": "#,0.##", "MoV Linked Share": "0%", "Trend Quarterly": "#,0.##", "Project Total Value": "#,0.##",
       "Unallocated Value": "#,0.##", "Women Target": "0%", "Women And Youth Target": "0%"}


def set_measures(text, ind):
    """Replace or add every measure in MEASURES inside the 'HiH Measures' table text (ind = measure indentation)."""
    for name, expr in MEASURES.items():
        names = f"'{re.escape(name)}'" + ("|" + re.escape(name) if re.fullmatch(r"\w+", name) else "")
        text = re.sub(rf"\n{ind}measure (?:{names}) = .*?(?=\n{ind}(?:measure|column|partition|annotation)\b|\n\S|\Z)", "", text, flags=re.S)
        block = f"{ind}measure '{name}' = {expr}\n" + (f"{ind}\tformatString: {FMT[name]}\n" if name in FMT else "") + "\n"
        k = text.index(f"\n{ind}column Dummy")
        text = text[:k + 1] + block + text[k + 1:]
    return text


# ====================================================================== model: Partners table (one slicer for Reporting, Entries, DataChecks)
PARTNERS_M = """let
    E = Table.SelectColumns(Entries, {"partner"}),
    R = Table.SelectColumns(Reporting, {"partner"}),
    D = Table.SelectColumns(DataChecks, {"partner"}),
    All = Table.Distinct(Table.Combine({E, R, D}), {"partner", Comparer.OrdinalIgnoreCase}),
    NoBlank = Table.SelectRows(All, each [partner] <> null and [partner] <> ""),
    Flag = Table.AddColumn(NoBlank, "is_partner", each if Text.StartsWith([partner], "Year 1") then "N" else "Y", type text)
in
    Flag"""
REL_TABLES = ("Entries", "Reporting", "DataChecks")


def partners_table(ind):
    i2, i3, i4 = ind + "\t", ind + "\t\t", ind + "\t\t\t"
    m = "\n".join(i4 + line for line in PARTNERS_M.splitlines())
    return (f"{ind}table Partners\n\n"
            f"{i2}column partner\n{i3}dataType: string\n{i3}summarizeBy: none\n{i3}sourceColumn: partner\n\n"
            f"{i2}column is_partner\n{i3}dataType: string\n{i3}isHidden\n{i3}summarizeBy: none\n{i3}sourceColumn: is_partner\n\n"
            f"{i2}partition Partners = m\n{i3}mode: import\n{i3}source =\n{m}\n\n")


def partner_rels(ind):
    return "".join(f"{ind}relationship rel_{t}_Partners\n{ind}\tfromColumn: {t}.partner\n{ind}\ttoColumn: Partners.partner\n\n" for t in REL_TABLES)


def read(p):
    return open(p, encoding="utf-8").read()


def write(p, t):
    open(p, "w", encoding="utf-8").write(t)


def move_aside(path):
    bin_ = os.path.join(HERE, "_to_delete")
    os.makedirs(bin_, exist_ok=True)
    dest, k = os.path.join(bin_, os.path.basename(path)), 1
    while os.path.exists(dest):
        dest, k = os.path.join(bin_, f"{os.path.basename(path)}_{k}"), k + 1
    os.rename(path, dest)


NEW_IND_COLS = ("women_target", "women_youth_target")


def indicator_cols(text, ind):
    """Adds the logframe participation-target columns to the Indicators table (idempotent)."""
    if "column women_target" in text or "column 'women_target'" in text:
        return text
    i2, i3 = ind + "\t", ind + "\t\t"
    cols = "".join(f"{i2}column {c}\n{i3}dataType: double\n{i3}formatString: 0%\n{i3}summarizeBy: none\n{i3}sourceColumn: {c}\n\n" for c in NEW_IND_COLS)
    k = text.index(f"\n{i2}partition Indicators = m")
    text = text[:k + 1] + cols + text[k + 1:]
    return text.replace('{"mov", type text}}', '{"mov", type text}, {"women_target", type number}, {"women_youth_target", type number}}', 1)


# --- live project model
ip = os.path.join(MODEL, "tables", "Indicators.tmdl")
write(ip, indicator_cols(read(ip), ""))
tp = os.path.join(MODEL, "tables", f"{M}.tmdl")
write(tp, set_measures(read(tp), "\t"))
if not os.path.exists(os.path.join(MODEL, "tables", "Partners.tmdl")):
    write(os.path.join(MODEL, "tables", "Partners.tmdl"), partners_table(""))
mp, rp = os.path.join(MODEL, "model.tmdl"), os.path.join(MODEL, "relationships.tmdl")
mt, rt = read(mp), read(rp)
if "ref table Partners" not in mt:
    mt = mt.replace("ref table 'HiH Measures'", "ref table Partners\nref table 'HiH Measures'")
if "rel_Entries_Partners" not in rt:
    rt = rt.rstrip("\n") + "\n\n" + partner_rels("")
# auto date/time off: Periods is already the calendar; drop the hidden LocalDateTable/DateTableTemplate tables
mt = mt.replace("annotation __PBI_TimeIntelligenceEnabled = 1", "annotation __PBI_TimeIntelligenceEnabled = 0")
mt = re.sub(r"ref table (?:LocalDateTable|DateTableTemplate)_[\w-]+\n", "", mt)
rt = re.sub(r"relationship [\w-]+\n(?:\t[^\n]*\n)*?\ttoColumn: (?:LocalDateTable|DateTableTemplate)_[^\n]*\n\n?", "", rt)
write(mp, mt)
write(rp, rt)
for f in os.listdir(os.path.join(MODEL, "tables")):
    if f.startswith(("LocalDateTable_", "DateTableTemplate_")):
        move_aside(os.path.join(MODEL, "tables", f))
pp = os.path.join(MODEL, "tables", "Periods.tmdl")
write(pp, re.sub(r"\n\t\tvariation Variation\n(?:\t\t\t[^\n]*\n)+", "\n", read(pp)))

# --- superseded snippets: hih_model.tmdl holds the whole model now
for old in ("hih_measures.dax", "hih_queries.pq"):
    if os.path.exists(os.path.join(HERE, old)):
        move_aside(os.path.join(HERE, old))

# --- paste script (hih_model.tmdl) kept in step with the project
hp = os.path.join(HERE, "hih_model.tmdl")
if os.path.exists(hp):
    h = read(hp)
    a = h.index("\ttable 'HiH Measures'")
    b = h.index("\n\trelationship ", a)
    h = h[:a] + set_measures(h[a:b], "\t\t") + h[b:]
    a = h.index("\ttable Indicators")
    b = h.index("\n\ttable ", a + 5)
    h = h[:a] + indicator_cols(h[a:b], "\t") + h[b:]
    if "\ttable Partners" not in h:
        h = h.replace("\ttable 'HiH Measures'", partners_table("\t") + "\ttable 'HiH Measures'", 1)
    if "rel_Entries_Partners" not in h:
        h = h.rstrip("\n") + "\n\n" + partner_rels("\t")
    write(hp, h)

print(f"{len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals, {len(MEASURES)} measures set")
