"""
Phase E analyses (decisions 52 and 54): trend-break alerts, commodities and education, impunity, and influence
group descriptives.

- RelationsAndConclusions.TrendAlerts: per municipality, the number of Saber 11 takers and of pupils against the
  municipality's own trend, net of the national year effect (log counts, municipality and year effects removed); an
  alert is two years or more in a row below the trend by more than 2 robust standard deviations (MAD). Beside each
  alert, what moved in the window (the alert years and the year before): coca, monoculture growth, mining
  royalties, oil, violence, high-confidence displacement, school closures.
- RelationsAndConclusions.CommodityEducation: municipal panel of the change in each commodity's intensity against
  the change in an education outcome, with municipality and year x peer-group effects (within transformation) and
  standard errors clustered by municipality; read both ways (better or worse).
- RelationsAndConclusions.ImpunityRates: conviction and archive rates of crimes against the public administration,
  by municipality and government (Fiscalia defendants, ProceedingOutcomes).
- RelationsAndConclusions.InfluenceDescriptives: concentration and persistence of contracting by municipality
  category (Ley 617) and term.

Run:  python -m panel.analysis.phase_e
"""
import numpy as np
import pandas as pd

from panel.load_db import connect, load


def read(sql):
    db = connect()
    d = pd.read_sql(sql, db)
    db.close()
    return d


def two_way(df, y, a="municipality_id", b="year", iters=50):
    """y with the means of a and of b removed (alternating projections)."""
    r = df[y].astype(float).copy()
    for _ in range(iters):
        r = r - r.groupby(df[a]).transform("mean")
        r = r - r.groupby(df[b]).transform("mean")
    return r


def series():
    takers = read("SELECT s.municipality_id, p.year, SUM(s.students) n FROM Education_Outcomes.MunicipalScores s "
                  "JOIN Education_Outcomes.ExamPeriods p ON p.id = s.exam_period_id GROUP BY s.municipality_id, p.year")
    pupils = read("SELECT c.municipality_id, y.year, SUM(y.enrolment) n FROM Education_Outcomes.SchoolYears y "
                  "JOIN Education_Outcomes.Schools c ON c.id = y.school_id GROUP BY c.municipality_id, y.year")
    return {"saber_takers": takers, "pupils": pupils}


def alerts(s: dict) -> pd.DataFrame:
    out = []
    for measure, d in s.items():
        d = d[d["n"] > 0].copy()
        d["ly"] = np.log(d["n"])
        d["r"] = two_way(d, "ly")
        rows = []
        for m, g in d.sort_values("year").groupby("municipality_id"):
            if len(g) < 6:
                continue
            x, r = g["year"].values.astype(float), g["r"].values
            slope, icpt = np.polyfit(x, r, 1)
            dev = r - (icpt + slope * x)
            mad = np.median(np.abs(dev - np.median(dev))) * 1.4826
            if mad <= 0:
                continue
            z = dev / mad
            below = z < -2
            # maximal runs of two years or more below the trend
            i = 0
            while i < len(below):
                if below[i]:
                    j = i
                    while j + 1 < len(below) and below[j + 1]:
                        j += 1
                    if j - i + 1 >= 2:
                        rows.append({"municipality_id": int(m), "measure": measure, "start_year": int(x[i]),
                                     "end_year": int(x[j]), "years": j - i + 1, "depth": float(z[i:j + 1].min())})
                    i = j + 1
                else:
                    i += 1
        out.append(pd.DataFrame(rows))
    a = pd.concat(out, ignore_index=True)
    print(f"  trend-break alerts: {len(a):,} {a['measure'].value_counts().to_dict() if len(a) else {}}")
    return a


def candidates(a: pd.DataFrame) -> pd.DataFrame:
    if a.empty:
        return a
    coca = read("SELECT municipality_id, year, hectares v FROM Territorial_Context.CocaCultivation")
    mining = read("SELECT municipality_id, year, SUM(royalties) v FROM Territorial_Context.MiningRoyalties GROUP BY municipality_id, year")
    oil = read("SELECT municipality_id, year, SUM(volume) v FROM Territorial_Context.HydrocarbonProduction GROUP BY municipality_id, year")
    crops = read("SELECT municipality_id, year, crop_id, SUM(planted) planted FROM Territorial_Context.CropAreas GROUP BY municipality_id, year, crop_id")
    mono = crops.assign(tot=crops.groupby(["municipality_id", "year"])["planted"].transform("sum"))
    mono = mono.assign(s=mono["planted"] / mono["tot"]).groupby(["municipality_id", "year"], as_index=False)["s"].max().rename(columns={"s": "v"})
    violence = read("SELECT municipality_id, year, final_violence_index v FROM RelationsAndConclusions.FinalViolenceIndex")
    disp = read("SELECT municipality_id, year, (confidence = 'high') v FROM RelationsAndConclusions.DisplacementAgreement")
    schools = read("SELECT c.municipality_id, y.year, COUNT(DISTINCT y.school_id) v FROM Education_Outcomes.SchoolYears y "
                   "JOIN Education_Outcomes.Schools c ON c.id = y.school_id GROUP BY c.municipality_id, y.year")

    def rises(src, name, rel=0.25):
        """the measure in the window (alert years and the year before) rose by more than rel against the 3 years
        before the window"""
        s = src.set_index(["municipality_id", "year"])["v"].astype(float)
        flags = []
        for r in a.itertuples(index=False):
            win = [s.get((r.municipality_id, y)) for y in range(r.start_year - 1, r.end_year + 1)]
            pre = [s.get((r.municipality_id, y)) for y in range(r.start_year - 4, r.start_year - 1)]
            win = [w for w in win if w is not None and not pd.isna(w)]
            pre = [w for w in pre if w is not None and not pd.isna(w)]
            if not win:
                flags.append(0)
            elif not pre or np.mean(pre) == 0:
                flags.append(int(max(win) > 0))
            else:
                flags.append(int(max(win) > (1 + rel) * np.mean(pre)))
        a[name] = flags

    rises(coca, "coca")
    rises(mono, "monoculture", rel=0.10)
    rises(mining, "mining")
    rises(oil, "oil")
    rises(violence, "violence")
    rises(disp, "displacement", rel=0)
    # school closures: the fewest schools in the window is 10% or more below the mean of the three years before
    s = schools.set_index(["municipality_id", "year"])["v"].astype(float)
    flags = []
    for r in a.itertuples(index=False):
        win = [s.get((r.municipality_id, y)) for y in range(r.start_year - 1, r.end_year + 1)]
        pre = [s.get((r.municipality_id, y)) for y in range(r.start_year - 4, r.start_year - 1)]
        win = [w for w in win if w is not None and not pd.isna(w)]
        pre = [w for w in pre if w is not None and not pd.isna(w)]
        flags.append(int(bool(win) and bool(pre) and min(win) <= 0.9 * np.mean(pre)))
    a["school_closures"] = flags
    a["candidates"] = a[["coca", "monoculture", "mining", "oil", "violence", "displacement", "school_closures"]].sum(axis=1)
    return a


def commodity_education() -> pd.DataFrame:
    import statsmodels.api as sm
    pop = read("SELECT municipality_id, year, population FROM RelationsAndConclusions.Population")
    pop["year"] = pop["year"].astype(int)
    peer = read("SELECT municipality_id, year, peer_group FROM RelationsAndConclusions.PeerGroups")
    coca = read("SELECT municipality_id, year, hectares coca FROM Territorial_Context.CocaCultivation")
    mining = read("SELECT municipality_id, year, SUM(royalties) mining FROM Territorial_Context.MiningRoyalties GROUP BY municipality_id, year")
    oil = read("SELECT municipality_id, year, SUM(volume) oil FROM Territorial_Context.HydrocarbonProduction GROUP BY municipality_id, year")
    scores = read("SELECT s.municipality_id, p.year, SUM(s.global_z * s.students) / SUM(s.students) saber_z "
                  "FROM Education_Outcomes.MunicipalScores s JOIN Education_Outcomes.ExamPeriods p ON p.id = s.exam_period_id "
                  "WHERE s.global_z IS NOT NULL GROUP BY s.municipality_id, p.year")
    enrol = read("SELECT municipality_id, year, dropout, net_enrolment FROM Education_Outcomes.EnrolmentAndDropout")
    d = pop.merge(peer, on=["municipality_id", "year"], how="left")
    for x in (coca, mining, oil, scores, enrol):
        d = d.merge(x, on=["municipality_id", "year"], how="left")
    d = d[d["population"] > 0]
    for c in ("coca", "mining", "oil"):
        d[c] = d[c].fillna(0) / d["population"] * 1000      # per 1,000 inhabitants
        d[c] = np.log1p(d[c])
    d["cell"] = d["year"].astype(str) + "_" + d["peer_group"].astype(str)
    rows = []
    for outcome in ("saber_z", "dropout", "net_enrolment"):
        for commodity in ("coca", "mining", "oil"):
            x = d.dropna(subset=[outcome, commodity, "peer_group"]).copy()
            if len(x) < 500:
                continue
            yv = two_way(x, outcome, "municipality_id", "cell")
            xv = two_way(x, commodity, "municipality_id", "cell")
            fit = sm.OLS(yv.values, xv.values).fit(cov_type="cluster", cov_kwds={"groups": x["municipality_id"].values})
            rows.append({"outcome": outcome, "commodity": commodity, "coef": float(fit.params[0]),
                         "se": float(fit.bse[0]), "p": float(fit.pvalues[0]), "n": int(len(x)),
                         "municipalities": int(x["municipality_id"].nunique()),
                         "years": f"{int(x['year'].min())}-{int(x['year'].max())}"})
    r = pd.DataFrame(rows)
    print("  commodities and education:")
    print(r.to_string(index=False))
    return r


def impunity() -> pd.DataFrame:
    o = read("SELECT municipality_id, year, stage, status, persons FROM RelationsAndConclusions.ProceedingOutcomes "
             "WHERE crime_title = 'PUBLIC ADMINISTRATION'")
    g = read("SELECT code, start_date, end_date FROM RelationsAndConclusions.Governments")
    g["a"], g["b"] = pd.to_datetime(g["start_date"]).dt.year, pd.to_datetime(g["end_date"]).dt.year
    o["government"] = None
    for r in g.itertuples(index=False):
        o.loc[(o["year"] >= r.a) & (o["year"] < r.b) & o["government"].isna(), "government"] = r.code
    o = o.dropna(subset=["government"])
    o["convicted"] = o["persons"].where(o["stage"].str.contains("Ejecuci"), 0)
    o["archived"] = o["persons"].where(o["stage"].str.contains("Indagaci") & o["status"].str.contains("Inactiv"), 0)
    r = o.groupby(["municipality_id", "government"], as_index=False)[["persons", "convicted", "archived"]].sum()
    r["conviction_rate"] = r["convicted"] / r["persons"]
    r["archive_rate"] = r["archived"] / r["persons"]
    nat = o.groupby("government")[["persons", "convicted", "archived"]].sum()
    print("  public administration, national: conviction "
          + ", ".join(f"{k} {v['convicted'] / v['persons']:.1%}" for k, v in nat.iterrows()))
    return r


def influence_descriptives() -> pd.DataFrame:
    g = read("SELECT i.term, p.category, i.hhi, i.top5_share, i.persistent_share, i.group_share FROM RelationsAndConclusions.InfluenceGroups i "
             "LEFT JOIN RelationsAndConclusions.PeerGroups p ON p.municipality_id = i.municipality_id AND p.year = CAST(LEFT(i.term, 4) AS UNSIGNED) + 3")
    if g.empty:
        return g
    g["category"] = g["category"].fillna("unknown").astype(str)
    r = g.groupby(["term", "category"], as_index=False).agg(
        municipalities=("hhi", "size"), median_hhi=("hhi", "median"), median_top5=("top5_share", "median"),
        median_persistence=("persistent_share", "median"), median_group_share=("group_share", "median"))
    print(r.to_string(index=False))
    return r


def main():
    a = candidates(alerts(series()))
    ce = commodity_education()
    imp = impunity()
    inf = influence_descriptives()
    db = connect()
    cur = db.cursor()
    for t in ("TrendAlerts", "CommodityEducation", "ImpunityRates", "InfluenceDescriptives"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.TrendAlerts", a,
         ["municipality_id", "measure", "start_year", "end_year", "years", "depth", "coca", "monoculture", "mining",
          "oil", "violence", "displacement", "school_closures", "candidates"])
    load(cur, "RelationsAndConclusions.CommodityEducation", ce,
         ["outcome", "commodity", "coef", "se", "p", "n", "municipalities", "years"])
    load(cur, "RelationsAndConclusions.ImpunityRates", imp,
         ["municipality_id", "government", "persons", "convicted", "archived", "conviction_rate", "archive_rate"])
    if len(inf):
        load(cur, "RelationsAndConclusions.InfluenceDescriptives", inf,
             ["term", "category", "municipalities", "median_hhi", "median_top5", "median_persistence", "median_group_share"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
