"""
The analyses that read the series (decision 47): who sits Saber, cohort exposure, before-and-after with
twins, spatial clustering, contracting networks, structural breaks, gaps, and where the variance lies.

    python -m panel.analysis.further [selection cohorts events spatial networks breaks gaps variance]

Each step writes its own table and can be run alone; with no argument all run, in that order.

- selection   SaberSelection: per municipality and exam period, school takers, takers outside the school
              (graduates, validating candidates), takers per population aged 16-17 and per grade-11 pupil,
              percentiles 10/50/90 of the global score (z within the period), the mean, and the mean if the
              missing part of the cohort sat at the observed 10th percentile (a bound under selection).
              Schools with fewer than 10 takers in a period have no score of their own (SchoolScores).
- small       SchoolScores.smoothed, SmallSchools (decision 49): every school's score pulled toward schools of its
              sector, area and peer group in proportion to how few takers it has; schools below 10 takers classified
              as official rural, official urban, adult or weekend programmes, or other private.
- cohorts     CohortExposure: for each birth year and municipality of residence, the mean rate and z of
              homicide (Police) and armed-conflict victims (CNMH) over the years the cohort was 6 to 16, the
              years covered, and the cohort's Saber outcome (takers, mean z).
- events      EventStudy, EventTwins: arrivals (oil palm first planted, coca jumping above 100 ha and
              doubling, mining royalties first paid, a first massacre after five years without one); each
              treated municipality gets the 3 nearest municipalities of its peer group with no such event in
              the window (on baseline population, rural share and the five sub-indices); outcomes Saber, net
              upper-secondary enrolment and dropout, from 5 years before to 5 after, treated minus twins,
              relative to the year before.
- spatial     SpatialAutocorrelation, LocalClusters: Moran's I of each sub-index per year (queen contiguity
              from MunicipalNeighbours, 999 permutations) and LISA clusters (high-high, low-low, high-low,
              low-high at p < 0.05).
- networks    ContractorReach, ContractConcentration, ContractorLinks: school-service contractors across
              municipalities, concentration per municipality, year and service (contractors, HHI, top share),
              and each contractor's links to sanctions (same document) and to the company register (as the
              company, or as its legal representative).
- breaks      SeriesBreaks: breaks in the national series of each measure (population-weighted for rates),
              found with dynamic programming on the mean (ruptures, BIC-like penalty), with the government in
              office in the break year.
- gaps        SaberGaps: mean global z per exam period by area (urban, rural), school sector and peer group.
- variance    VarianceShares: per exam period, the share of the variance of the global z between
              municipalities, between schools within a municipality and within schools; before and after
              removing household context (income bracket, mother's education, internet, computer, stratum).

Loads the tables named above in RelationsAndConclusions.
"""
import sys

import numpy as np
import pandas as pd

from panel.load_db import connect, load

MIN_TAKERS = 10


def frame(cur, sql):
    cur.execute(sql)
    df = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
    for c in df.columns:                              # SUM and AVG come back as Decimal
        if df[c].dtype == object and df[c].map(lambda v: type(v).__name__ == "Decimal").any():
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df


def replace(cur, table, df, cols):
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{table}")
    load(cur, f"RelationsAndConclusions.{table}", df, cols)
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")


def students(cur):
    """Every taker with the period z of the global score (ICFES's global since 2014-2, the five-test mean before)."""
    s = frame(cur, """SELECT s.id, s.exam_period_id period, s.municipality_id, s.school_id, s.area, s.taker_type,
                             s.birth_year, s.residence_municipality_id, COALESCE(c.global_score, c.global_mean) score
                      FROM Education_Outcomes.Students s JOIN Education_Outcomes.StudentScores c ON c.student_id = s.id""")
    s["score"] = pd.to_numeric(s["score"], errors="coerce")
    g = s.groupby("period")["score"]
    s["z"] = (s["score"] - g.transform("mean")) / g.transform("std")
    s["in_school"] = s["taker_type"].isna() | s["taker_type"].str.startswith("ESTUDIANTE", na=False)
    return s


def selection(cur, s):
    pop = frame(cur, "SELECT municipality_id, year, SUM(population) pop1617 FROM RelationsAndConclusions.PopulationBySexAge "
                     "WHERE age_from IN (16, 17) GROUP BY 1, 2")
    enr = frame(cur, "SELECT municipality_id, year, SUM(enrolled) grade11 FROM Education_Outcomes.UpperSecondaryEnrolment "
                     "WHERE grade = '11' GROUP BY 1, 2")
    d = s.dropna(subset=["municipality_id", "z"])
    school = d[d["in_school"]]
    agg = school.groupby(["municipality_id", "period"])["z"].agg(
        takers="size", mean="mean", p10=lambda x: x.quantile(0.1), p50="median", p90=lambda x: x.quantile(0.9)).reset_index()
    outside = d.groupby(["municipality_id", "period"])["in_school"].apply(lambda x: (~x).mean()).rename("outside_share").reset_index()
    agg = agg.merge(outside, on=["municipality_id", "period"], how="left")
    agg["year"] = agg["period"] // 10
    # both calendars of a year sit against the same cohort: participation is per year
    yearly = agg.groupby(["municipality_id", "year"])["takers"].sum().rename("year_takers").reset_index()
    agg = agg.merge(yearly, on=["municipality_id", "year"]).merge(pop, on=["municipality_id", "year"], how="left") \
             .merge(enr, on=["municipality_id", "year"], how="left")
    agg["per_population_16_17"] = agg["year_takers"] / (agg["pop1617"] / 2)
    agg["per_grade11"] = agg["year_takers"] / agg["grade11"]
    p = agg["per_grade11"].fillna(agg["per_population_16_17"]).clip(upper=1)
    agg["mean_if_missing_at_p10"] = p * agg["mean"] + (1 - p) * agg["p10"]
    agg = agg.replace([np.inf, -np.inf], np.nan)
    replace(cur, "SaberSelection", agg, ["municipality_id", "period", "takers", "outside_share", "per_population_16_17",
                                         "per_grade11", "mean", "p10", "p50", "p90", "mean_if_missing_at_p10"])
    sc = school.dropna(subset=["school_id"]).groupby(["school_id", "period"])["z"].agg(takers="size", mean="mean").reset_index()
    sc["mean"] = sc["mean"].where(sc["takers"] >= MIN_TAKERS)
    replace(cur, "SchoolScores", sc, ["school_id", "period", "takers", "mean"])
    print(f"  selection: {len(agg):,} municipality-periods; {len(sc):,} school-periods, "
          f"{(sc['takers'] < MIN_TAKERS).sum():,} below {MIN_TAKERS} takers without a score")


def cohorts(cur, s):
    ser = frame(cur, "SELECT municipality_id, year, measure, rate, z FROM RelationsAndConclusions.MunicipalSeries "
                     "WHERE area = 'total' AND measure IN ('homicide_police', 'conflict_victims')")
    d = s.dropna(subset=["birth_year", "residence_municipality_id", "z"]).copy()
    d["birth_year"] = d["birth_year"].astype(int)
    d = d[(d["birth_year"] > 1980) & (d["birth_year"] < 2012)]
    out = d.groupby(["residence_municipality_id", "birth_year"])["z"].agg(takers="size", mean_z="mean").reset_index()
    out = out.rename(columns={"residence_municipality_id": "municipality_id"})
    rows = []
    for m, g in ser.groupby("measure"):
        g = g.set_index(["municipality_id", "year"])
        for age in range(6, 17):
            k = out[["municipality_id", "birth_year"]].copy()
            k["year"] = k["birth_year"] + age
            k = k.join(g[["rate", "z"]], on=["municipality_id", "year"])
            k["measure"] = m
            rows.append(k)
    e = pd.concat(rows).groupby(["municipality_id", "birth_year", "measure"]).agg(
        exposure_rate=("rate", "mean"), exposure_z=("z", "mean"), years_covered=("rate", "count")).reset_index()
    e = e.merge(out, on=["municipality_id", "birth_year"])
    e = e[e["years_covered"] > 0]
    replace(cur, "CohortExposure", e, ["municipality_id", "birth_year", "measure", "exposure_rate", "exposure_z",
                                       "years_covered", "takers", "mean_z"])
    print(f"  cohorts: {len(e):,} municipality-cohort-measure rows")


def events(cur):
    ser = frame(cur, "SELECT municipality_id, year, measure, rate FROM RelationsAndConclusions.MunicipalSeries WHERE area = 'total'")
    sub = frame(cur, "SELECT municipality_id, year, theme, value FROM RelationsAndConclusions.SubIndices WHERE area = 'total'")
    peer = frame(cur, "SELECT municipality_id, year, peer_group, population FROM RelationsAndConclusions.PeerGroups")
    rural = frame(cur, "SELECT municipality_id, year, SUM(CASE WHEN area = 'rural' THEN population END) / SUM(population) rural_share "
                       "FROM RelationsAndConclusions.PopulationByArea GROUP BY 1, 2")
    palm = frame(cur, "SELECT a.municipality_id, a.year, SUM(a.planted) v FROM Territorial_Context.CropAreas a "
                      "JOIN Territorial_Context.Crops c ON c.id = a.crop_id WHERE c.name = 'PALMA DE ACEITE' GROUP BY 1, 2")
    coca = frame(cur, "SELECT municipality_id, year, hectares v FROM Territorial_Context.CocaCultivation")
    roy = frame(cur, "SELECT municipality_id, year, SUM(royalties) v FROM Territorial_Context.MiningRoyalties GROUP BY 1, 2")
    mas = frame(cur, "SELECT municipality_id, YEAR(day) year, COUNT(*) v FROM Physical_violence.ViolenceEvents "
                     "WHERE modality_code = 'MA' AND day IS NOT NULL GROUP BY 1, 2")

    def first_after_quiet(df, quiet, start):
        out = []
        for m, g in df[df["v"] > 0].groupby("municipality_id"):
            ys = sorted(g["year"].astype(int))
            for y in ys:
                if y >= start and not any(y - quiet <= x < y for x in ys):
                    out.append((m, y))
        return out

    ev = {"palm_arrival": first_after_quiet(palm, 3, 2010), "royalties_start": first_after_quiet(roy, 3, 2008),
          "massacre_after_quiet": first_after_quiet(mas, 5, 2006)}
    c = coca.sort_values(["municipality_id", "year"]).copy()
    c["prev"] = c.groupby("municipality_id")["v"].shift()
    ev["coca_surge"] = [(m, int(y)) for m, y in c[(c["v"] >= 100) & (c["v"] >= 2 * c["prev"].fillna(0))][["municipality_id", "year"]].itertuples(index=False)
                        if y >= 2004]
    base = sub.pivot_table(index=["municipality_id", "year"], columns="theme", values="value").reset_index()
    base = base.merge(peer, on=["municipality_id", "year"]).merge(rural, on=["municipality_id", "year"], how="left")
    base["log_pop"] = np.log(base["population"])
    traits = ["log_pop", "rural_share", "violence", "crime", "state", "production", "education"]
    outcomes = ser[ser["measure"].isin(["saber_global", "net_enrolment_upper", "dropout"])].pivot_table(
        index=["municipality_id", "year"], columns="measure", values="rate")
    twins, study = [], []
    for kind, lst in ev.items():
        treated_set = {m for m, _ in lst}
        for m, y in lst:
            b = base[base["year"] == y - 1]
            me = b[b["municipality_id"] == m]
            if me.empty:
                continue
            pool = b[(b["peer_group"] == me["peer_group"].iloc[0]) & ~b["municipality_id"].isin(treated_set)]
            cols = [t for t in traits if me[t].notna().all() and pool[t].notna().mean() > 0.8]
            pool = pool.dropna(subset=cols)
            if len(pool) < 3 or not cols:
                continue
            mu, sd = pool[cols].mean(), pool[cols].std().replace(0, 1)
            dist = np.sqrt((((pool[cols] - mu) / sd - ((me[cols] - mu) / sd).values) ** 2).sum(axis=1)).values
            idx = np.argsort(dist)[:3]
            tw = pool.iloc[idx]["municipality_id"].tolist()
            twins += [(kind, m, y, t, float(dist[i])) for t, i in zip(tw, idx)]
            for out in outcomes.columns:
                for rel in range(-5, 6):
                    yy = y + rel
                    tv = outcomes[out].get((m, yy), np.nan)
                    cv = np.nanmean([outcomes[out].get((t, yy), np.nan) for t in tw])
                    bt = outcomes[out].get((m, y - 1), np.nan)
                    bc = np.nanmean([outcomes[out].get((t, y - 1), np.nan) for t in tw])
                    study.append((kind, m, y, out, rel, (tv - bt) - (cv - bc)))
    t = pd.DataFrame(twins, columns=["event", "municipality_id", "event_year", "twin_id", "distance"])
    st = pd.DataFrame(study, columns=["event", "municipality_id", "event_year", "outcome", "rel_year", "diff"]).dropna()
    res = st.groupby(["event", "outcome", "rel_year"])["diff"].agg(mean="mean", se=lambda x: x.std(ddof=1) / np.sqrt(len(x)), n="size").reset_index()
    replace(cur, "EventTwins", t, ["event", "municipality_id", "event_year", "twin_id", "distance"])
    replace(cur, "EventStudy", res, ["event", "outcome", "rel_year", "mean", "se", "n"])
    print(f"  events: {t.groupby('event')['municipality_id'].nunique().to_dict()} treated municipalities; {len(res):,} event-time cells")


def spatial(cur):
    import libpysal
    from esda.moran import Moran, Moran_Local
    nb = frame(cur, "SELECT municipality_id, neighbour_id FROM RelationsAndConclusions.MunicipalNeighbours")
    sub = frame(cur, "SELECT municipality_id, year, theme, value FROM RelationsAndConclusions.SubIndices WHERE area = 'total'")
    neighbours = nb.groupby("municipality_id")["neighbour_id"].apply(list).to_dict()
    glob, loc = [], []
    labels = {1: "high-high", 2: "low-high", 3: "low-low", 4: "high-low"}
    for (theme, year), g in sub.groupby(["theme", "year"]):
        g = g[g["municipality_id"].isin(neighbours)].set_index("municipality_id")
        ids = list(g.index)
        keep = set(ids)
        nbd = {i: [j for j in neighbours[i] if j in keep] for i in ids}
        nbd = {i: v for i, v in nbd.items() if v}
        if len(nbd) < 30:
            continue
        ids = list(nbd)
        w = libpysal.weights.W({i: nbd[i] for i in ids}, silence_warnings=True)
        w.transform = "r"
        y = g.loc[ids, "value"].values
        mi = Moran(y, w, permutations=999)
        glob.append((theme, int(year), mi.I, mi.p_sim, len(ids)))
        ml = Moran_Local(y, w, permutations=999, seed=1)
        for i, q, p in zip(ids, ml.q, ml.p_sim):
            loc.append((i, int(year), theme, labels[q] if p < 0.05 else "not significant"))
    replace(cur, "SpatialAutocorrelation", pd.DataFrame(glob, columns=["theme", "year", "moran_i", "p_value", "municipalities"]),
            ["theme", "year", "moran_i", "p_value", "municipalities"])
    replace(cur, "LocalClusters", pd.DataFrame(loc, columns=["municipality_id", "year", "theme", "cluster"]),
            ["municipality_id", "year", "theme", "cluster"])
    print(f"  spatial: {len(glob):,} theme-years, {len(loc):,} local values")


def networks(cur):
    c = frame(cur, """SELECT c.contractor_document doc, c.contractor_name name, c.service, YEAR(c.signed) year, c.value,
                             e.municipality_id FROM Territorial_Context.SchoolServiceContracts c
                      JOIN Territorial_Context.ContractingEntities e ON e.nit = c.entity_nit
                      WHERE c.contractor_document IS NOT NULL AND c.service <> 'other_education'""")
    c["value"] = pd.to_numeric(c["value"], errors="coerce")
    reach = c.groupby(["doc", "service"]).agg(name=("name", "first"), municipalities=("municipality_id", "nunique"),
                                              contracts=("value", "size"), value=("value", "sum"),
                                              first_year=("year", "min"), last_year=("year", "max")).reset_index()
    m = c.dropna(subset=["municipality_id", "year"]).groupby(["municipality_id", "year", "service", "doc"])["value"].sum().reset_index()
    tot = m.groupby(["municipality_id", "year", "service"])["value"].transform("sum")
    m["s"] = (m["value"] / tot).where(tot > 0)
    conc = m.groupby(["municipality_id", "year", "service"]).agg(contractors=("doc", "nunique"), hhi=("s", lambda x: (x ** 2).sum()),
                                                                 top_share=("s", "max")).reset_index()
    docs = set(reach["doc"])
    sanc = frame(cur, "SELECT person_document doc, COUNT(*) n FROM State_Action.Sanctions WHERE person_document IS NOT NULL GROUP BY 1")
    comp = frame(cur, "SELECT nit doc, name, status FROM Territorial_Context.Companies WHERE nit IS NOT NULL")
    rep = frame(cur, "SELECT legal_representative_document doc, nit company_nit, name company FROM Territorial_Context.Companies "
                     "WHERE legal_representative_document IS NOT NULL")
    links = [pd.DataFrame({"doc": sanc.loc[sanc["doc"].isin(docs), "doc"], "link": "sanctioned", "detail": sanc.loc[sanc["doc"].isin(docs), "n"].astype(str) + " sanctions in force"}),
             pd.DataFrame({"doc": comp.loc[comp["doc"].isin(docs), "doc"], "link": "registered_company", "detail": comp.loc[comp["doc"].isin(docs), "status"]}),
             pd.DataFrame({"doc": rep.loc[rep["doc"].isin(docs), "doc"], "link": "legal_representative_of", "detail": rep.loc[rep["doc"].isin(docs), "company_nit"]})]
    links = pd.concat(links, ignore_index=True).drop_duplicates()
    links["detail"] = links["detail"].astype(str).str.slice(0, 255)
    reach["name"] = reach["name"].astype(str).str.slice(0, 255)
    replace(cur, "ContractorReach", reach, ["doc", "service", "name", "municipalities", "contracts", "value", "first_year", "last_year"])
    replace(cur, "ContractConcentration", conc, ["municipality_id", "year", "service", "contractors", "hhi", "top_share"])
    replace(cur, "ContractorLinks", links, ["doc", "link", "detail"])
    print(f"  networks: {len(reach):,} contractor-services; {(reach['municipalities'] > 1).sum():,} in more than one municipality; "
          f"{len(links):,} links ({links['link'].value_counts().to_dict()})")


def breaks(cur):
    import ruptures as rpt
    s = frame(cur, """SELECT s.measure, s.year, s.area, m.kind, SUM(s.value) v, SUM(p.population) pop, AVG(s.rate) mean_rate
                      FROM RelationsAndConclusions.MunicipalSeries s JOIN RelationsAndConclusions.SeriesMeasures m ON m.code = s.measure
                      JOIN RelationsAndConclusions.PeerGroups p ON p.municipality_id = s.municipality_id AND p.year = s.year
                      WHERE s.area = 'total' GROUP BY 1, 2, 3, 4""")
    gov = frame(cur, "SELECT code, YEAR(start_date) a, YEAR(end_date) b FROM RelationsAndConclusions.Governments")
    rows = []
    for (m, area), g in s.groupby(["measure", "area"]):
        g = g.sort_values("year")
        y = (g["v"] / g["pop"] * 1e5).values if g["kind"].iloc[0] == "rate" else g["mean_rate"].values
        y = y.astype(float)
        if len(y) < 8 or np.isnan(y).any():
            continue
        sigma = np.std(np.diff(y)) or 1
        bk = rpt.Dynp(model="l2", min_size=3).fit(y.reshape(-1, 1))
        best, best_cost = [], None
        for n in range(0, min(4, len(y) // 3)):
            try:
                pts = bk.predict(n_bkps=n) if n else [len(y)]
            except rpt.exceptions.BadSegmentationParameters:
                break
            cost = bk.cost.sum_of_costs(pts) + 2 * sigma ** 2 * np.log(len(y)) * (n + 1)
            if best_cost is None or cost < best_cost:
                best, best_cost = pts[:-1], cost
        for p in best:
            yr = int(g["year"].iloc[p])
            g_code = gov[(gov["a"] <= yr) & (gov["b"] > yr)]["code"]
            rows.append((m, area, yr, float(np.mean(y[:p])), float(np.mean(y[p:])), g_code.iloc[0] if len(g_code) else None))
    replace(cur, "SeriesBreaks", pd.DataFrame(rows, columns=["measure", "area", "break_year", "mean_before", "mean_after", "government"]),
            ["measure", "area", "break_year", "mean_before", "mean_after", "government"])
    print(f"  breaks: {len(rows):,} in {len(set(r[0] for r in rows))} measures")


def gaps(cur, s):
    sec = frame(cur, "SELECT id school_id, sector FROM Education_Outcomes.Schools")
    peer = frame(cur, "SELECT municipality_id, year, peer_group FROM RelationsAndConclusions.PeerGroups")
    d = s.dropna(subset=["z"]).merge(sec, on="school_id", how="left")
    d["year"] = d["period"] // 10
    d = d.merge(peer, on=["municipality_id", "year"], how="left")
    rows = []
    for dim in ("area", "sector", "peer_group"):
        g = d.dropna(subset=[dim]).groupby(["period", dim])["z"].agg(mean_z="mean", n="size").reset_index().rename(columns={dim: "group_value"})
        g["dimension"] = dim
        rows.append(g)
    out = pd.concat(rows, ignore_index=True)
    out["group_value"] = out["group_value"].astype(str).str.slice(0, 60)
    replace(cur, "SaberGaps", out, ["period", "dimension", "group_value", "mean_z", "n"])
    print(f"  gaps: {len(out):,} rows")


def variance(cur, s):
    hh = frame(cur, "SELECT student_id id, income_bracket_id, mother_education, has_internet, has_computer, stratum "
                    "FROM Student_Context.StudentHousehold")
    d = s.dropna(subset=["z", "municipality_id", "school_id"])
    d = d[d["in_school"]].merge(hh, on="id", how="left")
    rows = []

    def shares(df, col):
        tot = df[col].var(ddof=0)
        mm = df.groupby("municipality_id")[col].transform("mean")
        sm = df.groupby("school_id")[col].transform("mean")
        return (mm.var(ddof=0) / tot, (sm - mm).var(ddof=0) / tot, (df[col] - sm).var(ddof=0) / tot)

    for p, g in d.groupby("period"):
        if len(g) < 1000:
            continue
        b = shares(g, "z")
        rows.append((p, "raw", *b, len(g)))
        X = pd.get_dummies(g[["income_bracket_id", "mother_education", "has_internet", "has_computer", "stratum"]].astype("string").fillna("na"),
                           drop_first=True, dtype=float)
        if X.shape[1]:
            X.insert(0, "const", 1.0)
            beta, *_ = np.linalg.lstsq(X.values, g["z"].values, rcond=None)
            g = g.assign(resid=g["z"].values - X.values @ beta)
            rows.append((p, "after_household", *shares(g, "resid"), len(g)))
    out = pd.DataFrame(rows, columns=["period", "model", "between_municipalities", "between_schools", "within_schools", "students"])
    replace(cur, "VarianceShares", out, ["period", "model", "between_municipalities", "between_schools", "within_schools", "students"])
    print(f"  variance: {len(out):,} period-models")


def small(cur, s):
    """Schools below MIN_TAKERS (decision 49): an empirical Bayes score for every school, pulled toward schools of
    its sector, area and peer group; and the small ones classified, as a population of their own."""
    from panel.quality import eb_means
    sec = frame(cur, "SELECT id school_id, sector FROM Education_Outcomes.Schools")
    peer = frame(cur, "SELECT municipality_id, year, peer_group FROM RelationsAndConclusions.PeerGroups")
    attrs = frame(cur, """SELECT a.school_id, GROUP_CONCAT(DISTINCT v.value SEPARATOR '|') vals FROM Education_Outcomes.SchoolAttributes a
                          JOIN Education_Outcomes.SchoolAttributeValues v ON v.id = a.value_id
                          WHERE v.kind_code IN ('shift', 'educational_model') GROUP BY 1""")
    d = s.dropna(subset=["z", "school_id"])
    d = d[d["in_school"]]
    area = d.dropna(subset=["area"]).groupby("school_id")["area"].agg(lambda x: x.value_counts().index[0])
    within = d.groupby(["school_id", "period"])["z"].var(ddof=1).mean()
    sc = d.groupby(["school_id", "period"]).agg(students=("z", "size"), mean=("z", "mean"),
                                               municipality_id=("municipality_id", "first")).reset_index()
    sc["year"] = sc["period"] // 10
    sc = sc.merge(sec, on="school_id", how="left").merge(peer, on=["municipality_id", "year"], how="left")
    sc["area"] = sc["school_id"].map(area).fillna("UNKNOWN")
    sc["peer"] = sc["sector"].fillna("UNKNOWN") + " | " + sc["area"] + " | " + sc["peer_group"].fillna("none")
    sm, rel, ref = eb_means(sc, "mean", ["period"], within)
    sc["smoothed"], sc["reliability"] = sm, rel
    small = sc[sc["students"] < MIN_TAKERS].merge(attrs, on="school_id", how="left")
    v = small["vals"].fillna("").str.upper()
    adult = v.str.contains("FIN DE SEMANA|NOCTURNA|ADULTOS|EXTRAEDAD|CICLO", regex=True)
    off = small["sector"].eq("OFICIAL")
    small["kind"] = np.select([adult, off & small["area"].str.startswith("RUR"), off], ["adult_or_weekend", "official_rural", "official_urban"],
                              default="private_other")
    replace(cur, "SchoolScores", sc.rename(columns={"students": "takers"}).assign(mean=lambda x: x["mean"].where(x["takers"] >= MIN_TAKERS)),
            ["school_id", "period", "takers", "mean", "smoothed", "reliability"])
    replace(cur, "SmallSchools", small.rename(columns={"students": "takers"}),
            ["school_id", "period", "municipality_id", "takers", "kind", "sector", "area", "mean"])
    print(f"  small: {len(small):,} small school-periods by kind {small['kind'].value_counts().to_dict()}; "
          f"mean reliability of small schools {small['reliability'].mean():.2f}")


def main():
    steps = sys.argv[1:] or ["selection", "small", "cohorts", "events", "spatial", "networks", "breaks", "gaps", "variance"]
    db = connect()
    cur = db.cursor()
    s = students(cur) if set(steps) & {"selection", "small", "cohorts", "gaps", "variance"} else None
    for step in steps:
        fn = globals()[step]
        fn(cur, s) if step in ("selection", "small", "cohorts", "gaps", "variance") else fn(cur)
        db.commit()
    db.close()


if __name__ == "__main__":
    main()
