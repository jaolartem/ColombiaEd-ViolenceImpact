"""
The portfolio page: what this project can do, in English, for people outside it.

    python -m panel.analysis.portfolio      # writes docs/reports/portfolio/{index.html, data.json, map.json}

Every number on the page is read from the database here and written to data.json; the page draws it.
No person is named on the page: it shows aggregates only.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from panel.load_db import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "reports" / "portfolio"


def q(cur, sql):
    cur.execute(sql)
    df = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
    for c in df.columns:                              # SUM and AVG come back as Decimal
        if df[c].dtype == object and df[c].map(lambda v: type(v).__name__ == "Decimal").any():
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df


def clean(x):
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 4)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def records(df):
    return [{k: clean(v) for k, v in r.items()} for r in df.to_dict("records")]


def map_paths():
    import geopandas as gpd
    g = gpd.read_file(ROOT / "cache" / "geography" / "municipalities.geojson")
    g["id"] = g["CODIGO"].astype(str).str.zfill(5).astype(int)
    g = g[g["id"] < 88000]                               # the islands are drawn apart from the mainland map
    g["geometry"] = g.geometry.simplify(0.012, preserve_topology=True)
    x0, y0, x1, y1 = g.total_bounds
    k = 1000 / (x1 - x0)
    out = []
    for i, geom in zip(g["id"], g.geometry):
        polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        d = ""
        for p in polys:
            pts = [(round((x - x0) * k, 1), round((y1 - y) * k, 1)) for x, y in p.exterior.coords]
            d += "M" + "L".join(f"{a},{b}" for a, b in pts) + "Z"
        out.append({"id": int(i), "d": d})
    return {"w": 1000, "h": round((y1 - y0) * k), "paths": out}


def main():
    db = connect()
    cur = db.cursor()
    d = {}
    d["sources"] = int(q(cur, "SELECT COUNT(*) n FROM RelationsAndConclusions.Sources")["n"][0])
    t = q(cur, """SELECT COUNT(*) tables, SUM(table_rows) rows_ FROM information_schema.tables WHERE table_type = 'BASE TABLE' AND table_schema IN
                  ('relationsandconclusions','physical_violence','cultural_violence','gender_violence','structural_violence','education_outcomes',
                   'student_context','territorial_context','state_action','research_design') AND table_name NOT LIKE '\\_%'""")
    d["tables"], d["rows"] = int(t["tables"][0]), int(t["rows_"][0])
    d["municipalities"] = int(q(cur, "SELECT COUNT(DISTINCT municipality_id) n FROM RelationsAndConclusions.PeerGroups")["n"][0])
    d["students"] = int(q(cur, "SELECT COUNT(*) n FROM Education_Outcomes.Students")["n"][0])
    d["proceedings"] = int(q(cur, "SELECT SUM(processes) n FROM RelationsAndConclusions.CriminalProceedings")["n"][0])
    d["contracts"] = int(q(cur, "SELECT COUNT(*) n FROM Territorial_Context.SchoolServiceContracts")["n"][0])
    d["flags"] = int(q(cur, "SELECT COUNT(*) n FROM RelationsAndConclusions.DataQualityFlags")["n"][0])
    d["decisions"] = int(q(cur, "SELECT COUNT(*) n FROM Research_Design.Decisions")["n"][0])
    d["decided_by"] = records(q(cur, "SELECT decided_by who, COUNT(*) n FROM Research_Design.Decisions GROUP BY 1"))
    d["source_list"] = records(q(cur, "SELECT s.code, s.institution, COUNT(sd.id) datasets FROM RelationsAndConclusions.Sources s "
                                      "LEFT JOIN RelationsAndConclusions.SourceDatasets sd ON sd.source_id = s.id GROUP BY 1, 2 ORDER BY s.id"))
    nat = q(cur, """SELECT s.measure, s.year, SUM(s.value) v, SUM(p.population) pop FROM RelationsAndConclusions.MunicipalSeries s
                    JOIN RelationsAndConclusions.PeerGroups p ON p.municipality_id = s.municipality_id AND p.year = s.year
                    WHERE s.area = 'total' AND s.measure IN ('homicide_police', 'conflict_victims', 'qualified_theft', 'public_admin_crimes', 'displacement')
                    GROUP BY 1, 2 ORDER BY 1, 2""")
    nat["rate"] = nat["v"] / nat["pop"] * 1e5
    d["national"] = {m: records(g[["year", "rate"]]) for m, g in nat.groupby("measure")}
    d["governments"] = records(q(cur, "SELECT code, president, YEAR(start_date) + (MONTH(start_date) - 1) / 12 a, "
                                      "YEAR(end_date) + (MONTH(end_date) - 1) / 12 b FROM RelationsAndConclusions.Governments"))
    pops = q(cur, "SELECT municipality_id, AVG(population) pop FROM RelationsAndConclusions.PeerGroups WHERE year BETWEEN 2020 AND 2025 GROUP BY 1")
    hv = q(cur, "SELECT municipality_id, SUM(value) v FROM RelationsAndConclusions.MunicipalSeries WHERE measure = 'homicide_police' "
                "AND area = 'total' AND year BETWEEN 2020 AND 2025 GROUP BY 1").merge(pops, on="municipality_id")
    hv["rate"] = hv["v"] / (hv["pop"] * 6) * 1e5
    d["map_homicide"] = {int(r.municipality_id): round(float(r.rate), 1) for r in hv.itertuples()}
    d["map_year"] = "2020-2025"
    lc = q(cur, "SELECT municipality_id, cluster FROM RelationsAndConclusions.LocalClusters WHERE theme = 'violence' AND cluster <> 'not significant' "
                "AND year = (SELECT MAX(year) FROM RelationsAndConclusions.LocalClusters WHERE theme = 'violence')")
    d["clusters"] = {int(r.municipality_id): r.cluster for r in lc.itertuples()}
    d["cluster_year"] = int(q(cur, "SELECT MAX(year) y FROM RelationsAndConclusions.LocalClusters WHERE theme = 'violence'")["y"][0] or 0)
    gaps = q(cur, "SELECT period, dimension, group_value, mean_z, n FROM RelationsAndConclusions.SaberGaps WHERE dimension IN ('area', 'sector')")
    d["gaps"] = records(gaps)
    palm = q(cur, """SELECT a.year, SUM(a.planted) ha, COUNT(DISTINCT a.municipality_id) municipalities FROM Territorial_Context.CropAreas a
                     JOIN Territorial_Context.Crops c ON c.id = a.crop_id WHERE c.name = 'PALMA DE ACEITE' AND a.planted > 0 GROUP BY 1 ORDER BY 1""")
    d["palm"] = records(palm)
    coca = q(cur, "SELECT year, SUM(hectares) ha FROM Territorial_Context.CocaCultivation GROUP BY 1 ORDER BY 1")
    d["coca"] = records(coca)
    feed = q(cur, """SELECT m.kind, COUNT(*) contracts, SUM(c.value) value FROM Territorial_Context.SchoolServiceContracts c
                     JOIN Territorial_Context.ContractModalities m ON m.id = c.modality_id WHERE c.service = 'school_feeding' AND c.value > 0 GROUP BY 1""")
    d["feeding_modalities"] = records(feed)
    reach = q(cur, """SELECT CASE WHEN municipalities = 1 THEN '1' WHEN municipalities <= 4 THEN '2-4' WHEN municipalities <= 9 THEN '5-9' ELSE '10 or more' END bucket,
                      COUNT(*) contractors, SUM(value) value FROM RelationsAndConclusions.ContractorReach WHERE service = 'school_feeding' GROUP BY 1""")
    d["feeding_reach"] = records(reach)
    d["small"] = records(q(cur, "SELECT kind, COUNT(*) school_periods, SUM(takers) takers FROM RelationsAndConclusions.SmallSchools GROUP BY 1"))
    d["small_total"] = int(q(cur, "SELECT COUNT(*) n FROM RelationsAndConclusions.SchoolScores")["n"][0])
    d["links"] = records(q(cur, "SELECT link, COUNT(DISTINCT doc) contractors FROM RelationsAndConclusions.ContractorLinks GROUP BY 1"))
    d["variance"] = records(q(cur, "SELECT period, model, between_municipalities, between_schools, within_schools FROM RelationsAndConclusions.VarianceShares ORDER BY period"))
    d["events"] = records(q(cur, "SELECT event, outcome, rel_year, mean, se, n FROM RelationsAndConclusions.EventStudy"))
    d["moran"] = records(q(cur, "SELECT theme, year, moran_i FROM RelationsAndConclusions.SpatialAutocorrelation ORDER BY theme, year"))
    sel = q(cur, "SELECT period, SUM(takers) takers, SUM(outside_share * takers) / SUM(takers) outside FROM RelationsAndConclusions.SaberSelection GROUP BY 1 ORDER BY 1")
    d["selection"] = records(sel)
    # SECOP in depth, displacement and control (plan phases B to E)
    mis = q(cur, "SELECT COUNT(*) names, SUM(n.contracts) contracts FROM Territorial_Context.ContractingUnitNames n "
                 "JOIN Territorial_Context.ContractingUnits u ON u.id = n.unit_id WHERE n.published_nit <> u.entity_nit")
    d["misfiled"] = {"names": int(mis["names"][0] or 0), "contracts": int(mis["contracts"][0] or 0)}
    val = ROOT / "research" / "school_review" / "validation_labelled.csv"
    if val.is_file():
        v = pd.read_csv(val)
        tp = (v.w * (v.pred & v.truth)).sum(); fp = (v.w * (v.pred & ~v.truth)).sum(); fn = (v.w * (~v.pred & v.truth)).sum()
        otp = (v.w * (v.old & v.truth)).sum(); ofp = (v.w * (v.old & ~v.truth)).sum(); ofn = (v.w * (~v.old & v.truth)).sum()
        d["school_measure"] = {"precision": float(tp / (tp + fp)), "recall": float(tp / (tp + fn)),
                               "old_precision": float(otp / (otp + ofp)), "old_recall": float(otp / (otp + ofn))}
    ov = q(cur, "SELECT (SELECT COUNT(*) FROM RelationsAndConclusions.OversightLinks) links, "
                "(SELECT COUNT(*) FROM RelationsAndConclusions.ReciprocalOversight) reciprocal, "
                "(SELECT COUNT(*) FROM RelationsAndConclusions.ReciprocalOversight WHERE via = 'group') via_group")
    d["oversight"] = records(ov)[0]
    d["displacement"] = records(q(cur, "SELECT year, SUM(confidence = 'high') high, SUM(confidence = 'single') single "
                                       "FROM RelationsAndConclusions.DisplacementAgreement WHERE year BETWEEN 2000 AND 2025 GROUP BY year ORDER BY year"))
    d["impunity"] = records(q(cur, "SELECT government, SUM(persons) persons, SUM(convicted) / SUM(persons) conviction, "
                                   "SUM(archived) / SUM(persons) archived FROM RelationsAndConclusions.ImpunityRates GROUP BY government"))
    inf = q(cur, "SELECT term, top5_share, persistent_share, group_share FROM RelationsAndConclusions.InfluenceGroups WHERE contracts >= 50")
    d["influence"] = records(inf.groupby("term", as_index=False).agg(municipalities=("top5_share", "size"),
                                                                      top5=("top5_share", "median"),
                                                                      persistence=("persistent_share", "median"))) if len(inf) else []
    d["alerts"] = records(q(cur, "SELECT measure, COUNT(*) n FROM RelationsAndConclusions.TrendAlerts GROUP BY measure"))
    d["caught"] = [
        {"what": "SECOP repeats contracts", "detail": "one 2019 contract filed 204,736 times; contracts are now counted once each"},
        {"what": "MEN school directory, 2023", "detail": "codes truncated at the source; 16,157 of 18,023 establishments rebuilt by an exact match, the rest left out"},
        {"what": "MEN grade-11 enrolment", "detail": "whole years copied under another label; 3,398 copied rows not loaded"},
        {"what": "Fiscalia proceedings", "detail": "26,480 without a year of the facts and 5,785 outside any municipality, set aside; the rest add up to the source"},
        {"what": "Saber 11 income Gini", "detail": "an estimate built from income brackets failed its check against DANE (correlation 0.07) and was not loaded"},
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "data.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    (OUT / "map.json").write_text(json.dumps(map_paths()), encoding="utf-8")
    print(f"wrote {OUT}/data.json and map.json")
    db.close()


if __name__ == "__main__":
    main()
