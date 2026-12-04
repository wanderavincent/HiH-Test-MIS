#!/usr/bin/env python3
"""Writes DEMO values to data/demo/values_demo.csv so the MIS can be shown to partners before real data exists.

Every row is flagged is_demo = Y and the MIS shows a banner while demo rows are in use.
Numbers are invented: they follow each indicator's planned path times a made-up performance factor,
with a few deliberate reporting gaps so the 'reporting status' view has something to show.

  python scripts/generate_demo.py
"""
import csv
import datetime as dt
import os
import random

from hih import INDS, ROOT, expected, periods_between, q_end, q_index

random.seed(42)
FIRST, LAST = "2025-Q1", "2026-Q3"
QS = periods_between(FIRST, LAST)
WWF, KT, RA, CI = "WWF-Kenya", "KWCA/TTWCA", "Rhino Ark", "CIFOR-ICRAF"

# which quarters each partner submitted (deliberate gaps)
SUBMITTED = {
    WWF: set(QS),
    KT: set(QS) - {"2025-Q3", "2026-Q3"},
    RA: set(QS) - {"2025-Q4", "2026-Q3"},
    CI: set(QS) - {"2025-Q1", "2026-Q3"},
}
COLS = ["period", "indicator_code", "landscape", "disagg_type", "disagg_value", "value", "partner", "source",
        "source_document", "reference", "submitted_on", "is_demo"]
rows = []


def src_doc(ind):
    if ind["unit"] == "EUR":
        return "Financial report"
    if ind["people"] and ind["calc"] == "sum":
        return "Attendance sheet"
    if ind["route"] == "gis_report":
        return "GIS / remote sensing"
    if ind["route"] == "kobo_survey":
        return "Survey or assessment report"
    return "Narrative report"


def sub_date(period, partner):
    return (q_end(period) + dt.timedelta(days=random.randint(9, 38))).isoformat()


def emit(period, ind, ls, partner, total, fem=None, male=None, youth=None):
    base = dict(period=period, indicator_code=ind["code"], landscape=ls, partner=partner, source="demo",
                source_document=src_doc(ind), reference=f"{period} report, p.{random.randint(2, 18)}",
                submitted_on=sub_date(period, partner), is_demo="Y")
    rows.append({**base, "disagg_type": "total", "disagg_value": "All", "value": total})
    if fem is not None:
        rows.append({**base, "disagg_type": "sex", "disagg_value": "Female", "value": fem})
    if male is not None:
        rows.append({**base, "disagg_type": "sex", "disagg_value": "Male", "value": male})
    if youth is not None:
        rows.append({**base, "disagg_type": "youth", "disagg_value": "Youth", "value": youth})


def fmt(ind, x):
    u = ind["unit"]
    if u in ("ha", "km"):
        return round(x, 1)
    if u == "EUR":
        return round(x / 1000) * 1000
    return int(round(x))


PERF = [0.45, 0.7, 0.85, 0.95, 1.0, 1.0, 1.05, 1.15]
FIRST_PARTNER_START = {CI: "2025-Q2"}


def main():
    for ind in INDS.values():
        code, calc = ind["code"], ind["calc"]
        lss = ind["landscapes"]
        partners = ind["partners"]
        B = ind["baseline"]["all"]
        M, T = ind["milestone"]["all"], ind["target"]["all"]

        # ---------- additive results (counts, area, money, people)
        if calc == "sum":
            perf = random.choice(PERF)
            mau_share = random.uniform(0.45, 0.62) if len(lss) == 2 else 1.0
            fsh, ysh = random.uniform(0.42, 0.58), random.uniform(0.28, 0.5)
            ps = {p: (0.6 if k == 0 else 0.4 / max(1, len(partners) - 1)) for k, p in enumerate(partners)} if len(partners) > 1 else {partners[0]: 1.0}
            base0 = B or 0
            cum_plan = {q: max(0.0, expected(base0, M, T, q_end(q)) - base0) * perf * random.uniform(0.94, 1.06) for q in QS}
            prev = 0.0
            for q in QS:   # make the planned cumulative path monotone
                cum_plan[q] = max(prev, cum_plan[q])
                prev = cum_plan[q]
            for ls in lss:
                lsh = 1.0 if len(lss) == 1 else (mau_share if ls == "MAU" else 1 - mau_share)
                for p, psh in ps.items():
                    emitted_cum, pending_from = 0.0, None
                    start = FIRST_PARTNER_START.get(p, FIRST)
                    for q in QS:
                        if q_index(q) < q_index(start):
                            continue
                        if q not in SUBMITTED[p]:
                            continue
                        target_cum = cum_plan[q] * lsh * psh
                        v = fmt(ind, target_cum) - fmt(ind, emitted_cum)
                        emitted_cum = target_cum
                        if v < 0:
                            v = 0
                        if ind["people"]:
                            t = int(v)
                            fem = int(round(t * min(0.95, max(0.05, fsh + random.uniform(-0.04, 0.04)))))
                            youth = min(t, int(round(t * min(0.95, max(0.05, ysh + random.uniform(-0.05, 0.05))))))
                            emit(q, ind, ls, p, t, fem, t - fem, youth)
                        else:
                            emit(q, ind, ls, p, v)
        # ---------- rolling 12 month counts (incidents, conflict events)
        elif calc == "rolling12":
            for ls in lss:
                partner = WWF if (code == "IMP-4" and ls == "MAU") else \
                          (RA if (code == "SO2-2" and ls == "MAU") else KT)
                if code == "SO2-2":
                    seq = [round(190 * (0.965 ** k) * random.uniform(0.9, 1.08)) for k in range(len(QS))] if ls == "MAU" \
                        else [3, 2, 2, 2, 1, 2, 1]
                else:
                    seq = [2, 3, 1, 2, 2, 1, 2] if ls == "MAU" else [1, 0, 1, 1, 0, 1, 0]
                carry = 0
                for q, v in zip(QS, seq):
                    if q not in SUBMITTED[partner]:
                        carry += v
                        continue
                    emit(q, ind, ls, partner, v + carry)
                    carry = 0
        # ---------- level indicators
        else:
            if code in ("SO1-1.3", "O1.2-3"):      # quarterly shares of women / youth
                for ls in lss:
                    partner = partners[0] if code == "O1.2-3" else KT
                    w0 = {"MAU": 38.0, "TSV": 32.0, "SOK": 32.0}[ls]
                    y0 = {"MAU": 14.0, "TSV": 9.0, "SOK": 11.0}[ls]
                    for k, q in enumerate(QS):
                        if q not in SUBMITTED[partner] or k == 0:
                            continue
                        w = round(w0 + 0.9 * k + random.uniform(-0.6, 0.6), 1)
                        y = round(y0 + 1.4 * k + random.uniform(-0.8, 0.8), 1)
                        emit(q, ind, ls, partner, w, fem=w, youth=y)
            elif ind["periodicity"] in ("annual", "biennial"):
                spec = {"SO1-1": {"MAU": 54.0, "TSV": 47.0}, "SO2-3": {"MAU": 58.0, "TSV": 61.0},
                        "SO3-1": {"MAU": 49.2, "TSV": 41.7}}
                if code == "IMP-3":
                    continue   # biennial survey, next round not yet due
                perf = random.choice([0.6, 0.9, 1.0, 1.1])
                for ls in lss:
                    partner = partners[0]
                    if code in spec:
                        v = spec[code][ls]
                    else:
                        b = ind["baseline"].get(ls) if ind["scope"] == "split" else B
                        t = ind["target"].get(ls) if ind["scope"] == "split" else T
                        m = ind["milestone"].get(ls) if ind["scope"] == "split" else M
                        if b is None or t is None:
                            continue
                        v = round(b + (expected(b, m, t, q_end("2025-Q4")) - b) * perf, 1)
                    emit("2025-Q4", ind, ls, partner, v)
    out = os.path.join(ROOT, "data", "demo")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "values_demo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} demo rows, {len({r['indicator_code'] for r in rows})} indicators")


if __name__ == "__main__":
    main()
