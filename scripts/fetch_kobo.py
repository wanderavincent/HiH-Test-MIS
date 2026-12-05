#!/usr/bin/env python3
"""Optional Kobo route. Pulls submissions from KoboToolbox and writes AGGREGATED indicator values only.
Raw submissions (names, GPS, household records) are never written into the repository.

  python scripts/fetch_kobo.py --list        # print the forms this token can see (uid, name, submissions)
  python scripts/fetch_kobo.py               # apply config/kobo_mapping.json -> data/source/kobo_entries.csv

Environment
  KOBO_TOKEN   API token (a repository secret on GitHub, never in the code)
  KOBO_SERVER  default https://eu.kobotoolbox.org

Mapping file (config/kobo_mapping.json) is a list of rules. One rule turns one form into one indicator:
  {
    "form_uid": "aXXXXXXXXXXXXXXXXXXXXX",
    "indicator_code": "O1.1-2",
    "partner": "KWCA",                           # one of: WWF, KWCA, TTWCA, Rhino Ark, CIFOR-ICRAF
    "aggregate": "count" | "sum" | "mean",       # count submissions, add up a numeric field, or average it
                                                 # (indicators reported as a level, e.g. %, are always averaged)
    "field": "participants_total",               # for "sum"
    "date_field": "training_date",               # default: _submission_time
    "landscape_field": "landscape",              # answer values mapped below
    "landscape_map": {"mau": "MAU", "tsavo": "TSV"},
    "female_field": "participants_female",       # optional numeric fields for people indicators
    "male_field": "participants_male",
    "youth_field": "participants_youth",
    "filter": {"field": "activity_type", "equals": "governance_training"}   # optional
  }
Kobo quirks handled: every value arrives as text; group fields arrive as "group/field" (the last part is matched).
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

from hih import REG, ROOT, date_to_p as date_to_q

INDS = {i["code"]: i for i in REG["indicators"]}

SERVER = os.environ.get("KOBO_SERVER", "https://eu.kobotoolbox.org").rstrip("/")
TOKEN = os.environ.get("KOBO_TOKEN", "")
COLS = ["period", "indicator_code", "partner", "landscape", "description", "site", "start_date", "end_date", "value",
        "women", "men", "youth", "ip", "status", "mov_type", "mov_link", "remarks", "source", "source_file", "is_demo"]


def api(path):
    req = urllib.request.Request(SERVER + path, headers={"Authorization": f"Token {TOKEN}", "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit(f"Kobo refused the token ({e.code}). Check KOBO_TOKEN and KOBO_SERVER ({SERVER}).")
            if attempt == 2:
                raise
        except urllib.error.URLError:
            if attempt == 2:
                raise
        time.sleep(2 * (attempt + 1))


def list_forms():
    data = api("/api/v2/assets/?format=json&limit=200")
    print(f"{SERVER}: {data.get('count')} assets")
    for a in data.get("results", []):
        if a.get("asset_type") != "survey":
            continue
        print(f"{a['uid']}  {a.get('deployment__submission_count', 0):>6} submissions  "
              f"{'ARCHIVED ' if a.get('deployment__active') is False else ''}{a['name']}")


def submissions(uid):
    out, url = [], f"/api/v2/assets/{uid}/data/?format=json&limit=1000"
    while url:
        page = api(url)
        out += page.get("results", [])
        nxt = page.get("next")
        url = nxt.replace(SERVER, "") if nxt else None
    return out


def field(rec, name):
    if name in rec:
        return rec[name]
    for k, v in rec.items():
        if k.split("/")[-1] == name:
            return v
    return None


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def run():
    mp_path = os.path.join(ROOT, "config", "kobo_mapping.json")
    rules = json.load(open(mp_path)) if os.path.exists(mp_path) else []
    rules = [r for r in rules if r.get("form_uid") and r.get("indicator_code") in INDS]
    out_rows = []
    cache = {}
    for rule in rules:
        uid, code = rule["form_uid"], rule["indicator_code"]
        if uid not in cache:
            cache[uid] = submissions(uid)
        recs = cache[uid]
        flt = rule.get("filter")
        if flt:
            recs = [r for r in recs if str(field(r, flt["field"])) == str(flt["equals"])]
        agg = {}   # (period, landscape) -> dict(total, f, m, y)
        latest = {}
        for r in recs:
            raw = field(r, rule.get("date_field", "_submission_time")) or r.get("_submission_time")
            try:
                d = dt.date.fromisoformat(str(raw)[:10])
            except ValueError:
                continue
            ls = rule.get("landscape_map", {}).get(str(field(r, rule.get("landscape_field", "landscape"))).lower(), None) \
                or (INDS[code]["landscapes"][0] if len(INDS[code]["landscapes"]) == 1 else None)
            if ls is None:
                continue
            key = (date_to_q(d), ls)
            a = agg.setdefault(key, dict(total=0.0, n=0, vals=[], f=0.0, m=0.0, y=0.0, has_f=False, has_m=False, has_y=False))
            latest[key] = max(latest.get(key, ""), str(r.get("_submission_time", ""))[:10])
            if rule.get("aggregate", "count") == "count":
                inc = 1.0
            else:
                inc = num(field(r, rule.get("field", "")))
                if inc is None:
                    continue   # a blank answer is not a zero
            a["total"] += inc
            a["n"] += 1
            a["vals"].append(inc)
            for tag, fld in (("f", "female_field"), ("m", "male_field"), ("y", "youth_field")):
                if rule.get(fld):
                    v = num(field(r, rule[fld]))
                    if v is not None:
                        a[tag] += v
                        a["has_" + tag] = True
        for (per, ls), a in sorted(agg.items()):
            if not a["n"]:
                continue
            level = INDS[code]["calc"] == "latest" or rule.get("aggregate") == "mean"
            out_rows.append(dict(period=per, indicator_code=code, partner=rule.get("partner", "WWF"), landscape=ls,
                                 description=f"Kobo form {uid} ({a['n']} submissions in the quarter)", site="", start_date="",
                                 end_date=latest[(per, ls)], value=round(sum(a["vals"]) / a["n"], 4) if level else a["total"], women=a["f"] if a["has_f"] else "",
                                 men=a["m"] if a["has_m"] else "", youth=a["y"] if a["has_y"] else "", ip="",
                                 status="Completed", mov_type="Kobo submissions", mov_link=f"{SERVER}/#/forms/{uid}/data/table",
                                 remarks="", source="kobo", source_file="", is_demo="N"))
        print(f"{code} <- {uid}: {len(recs)} submissions")
    path = os.path.join(ROOT, "data", "source", "kobo_entries.csv")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out_rows)
    print(f"{len(rules)} rule(s), {len(out_rows)} aggregated values written")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if not TOKEN:
        sys.exit("KOBO_TOKEN is not set.")
    list_forms() if a.list else run()
