#!/usr/bin/env python3
"""Writes invented tracker entries to data/demo/entries_demo.csv for the public demo site.

Every row is flagged is_demo = Y and the page shows a banner while demo data is in use.
Numbers follow each indicator's planned path times a made-up performance factor, with some
reporting gaps and missing MoV links so the Partners and Data quality views have something to show.
"""
import csv
import os
import random

from hih import REG, ROOT, p_end, p_index, periods_between, plan_points, plan_value

random.seed(7)
QS = periods_between("Y1-Q1", "Y2-Q2")
PARTNERS = ["WWF", "KWCA", "TTWCA", "Rhino Ark", "CIFOR-ICRAF"]
MISSING = {("KWCA", "Y2-Q1"), ("CIFOR-ICRAF", "Y1-Q1"), ("TTWCA", "Y1-Q3"), ("Rhino Ark", "Y1-Q4")}
COLS = ["period", "indicator_code", "partner", "landscape", "description", "site", "start_date", "end_date", "value",
        "women", "men", "youth", "ip", "status", "mov_type", "mov_link", "remarks", "source", "source_file", "is_demo"]
SITES = {"MAU": ["Nyangores CFA", "Kiptunga CFA", "Olenguruone CFA", "Nairotia CFA"],
         "TSV": ["Mbale Conservancy", "Amaka Conservancy", "Bura Conservancy", "Kasigau"], "SOK": ["Nairobi", "Voi"]}
rows = []


def emit(q, code, partner, ls, desc, value=None, w=None, m=None, y=None, ip=None):
    s = p_end(q)
    rows.append(dict(period=q, indicator_code=code, partner=partner, landscape=ls, description=f"[DEMO] {desc}",
                     site=random.choice(SITES[ls]), start_date=s.replace(day=1).isoformat(), end_date=s.isoformat(),
                     value=value, women=w, men=m, youth=y, ip=ip, status="Completed",
                     mov_type="Attendance list" if w is not None else "Activity report",
                     mov_link="" if random.random() < 0.18 else f"MoVs/{partner}/{q}/demo_{len(rows) + 1}.pdf",
                     remarks="", source="demo", source_file="", is_demo="Y"))


def main():
    for ind in REG["indicators"]:
        code, calc = ind["code"], ind["calc"]
        partners = [p for p in ind["partners"] if p in PARTNERS] or ["WWF"]
        lss = [l for l in ind["landscapes"] if l in ("MAU", "TSV")] or ["SOK"]
        if calc == "sum":
            pts = plan_points(ind, "ALL" if ind["scope"] != "split" else "MAU")
            if not pts:
                continue
            perf = random.choice([0.4, 0.7, 0.9, 1.0, 1.05, 1.2])
            B = pts[0][1]
            prev = B
            if B:
                emit("Y1-Q1", code, partners[0], lss[0], "Existing at baseline", B)
            for q in QS:
                cum = B + (plan_value(pts, p_end(q)) - B) * perf
                inc = round(cum - prev, 1 if ind["unit"] in ("ha", "km") else 0)
                if inc <= 0:
                    continue
                prev += inc
                ls = random.choice(lss)
                partner = random.choice(partners)
                if (partner, q) in MISSING:
                    partner = partners[0] if (partners[0], q) not in MISSING else "WWF"
                if ind["people"]:
                    t = int(inc)
                    w = int(round(t * random.uniform(0.35, 0.6)))
                    has_split = random.random() > 0.15
                    emit(q, code, partner, ls, ind["name"], t, w if has_split else None, (t - w) if has_split else None,
                         int(round(t * random.uniform(0.2, 0.5))), int(round(t * random.uniform(0, 0.1))))
                else:
                    emit(q, code, partner, ls, ind["name"], inc)
        elif calc == "rolling12":
            for ls in lss:
                for k, q in enumerate(QS):
                    base = 180 if (code == "SO2-2" and ls == "MAU") else 3
                    v = max(0, round(base / 4 * (0.97 ** k) * random.uniform(0.8, 1.2)))
                    emit(q, code, "Rhino Ark" if ls == "MAU" else "KWCA", ls, ind["name"], v)
        else:
            for ls in lss:
                b = ind["baseline"].get(ls) if ind["scope"] == "split" else ind["baseline"].get("all")
                if b is None:
                    continue
                if code in ("SO1-1.3", "O1.2-3"):
                    for k, q in enumerate(QS[3:]):
                        v = round(b + 1.2 * (k + 1) + random.uniform(-1, 1), 1) if b else round(30 + 2 * k, 1)
                        emit(q, code, partners[0], ls, ind["name"], v, w=v, y=round(12 + 1.5 * k, 1))
                elif ind["frequency" if "frequency" in ind else "periodicity"] in ("annual", "Annually", "Annual"):
                    emit("Y1-Q4", code, partners[0], ls, ind["name"], round(b * random.uniform(0.98, 1.06), 2))
    out = os.path.join(ROOT, "data", "demo")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "entries_demo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} demo entries")


if __name__ == "__main__":
    main()
