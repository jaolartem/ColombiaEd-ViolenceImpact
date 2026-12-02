"""
The analyses that read the series (decision 47): who sits Saber, cohort exposure, before-and-after with
twins, spatial clustering, contracting networks, structural breaks, gaps, and where the variance lies.

    python -m panel.analysis.further [selection cohorts events spatial networks breaks gaps variance]

Each step writes its own table and can be run alone; with no argument all run, in that order.

Saber 11 (decision 97): every score is a z against the distribution of all takers of a calendar A period. A calendar A
taker is measured within its own period; a calendar B taker against the latest calendar A period on the same scale, of
its year or before. The two calendars share one ruler and are always read apart: a period ending in 1 is calendar B.

- selection   SaberSelection: per municipality and exam period, school takers, takers outside the school
              (graduates, validating candidates), takers per population aged 16-17 and per grade-11 pupil,
              percentiles 10/50/90 of the global score (z within the period), the mean, and the mean if the
              missing part of the cohort sat at the observed 10th percentile (a bound under selection).
              Schools with fewer than 10 takers in a period have no score of their own (SchoolScores).
- small       SchoolScores.smoothed, SmallSchools (decision 49): every school's score pulled toward schools of its
              sector, area and peer group in proportion to how few takers it has; schools below 10 takers classified
              as official rural, official urban, adult or weekend programmes, or other private.
- calendars   SaberCalendars: calendar A and B school takers per year and sector (all, official, private): takers,
              schools, schools with takers in both calendars, municipalities, private share, raw mean, z against
              calendar A (mean, p10, p50, p90), and the calendar B gap after school sector and household context.
- cohorts     CohortExposure (calendar A): for each birth year and municipality of residence, the mean rate and z of
              homicide (Police) and armed-conflict victims (CNMH) over the years the cohort was 6 to 16, the
              years covered, and the cohort's Saber outcome (takers, mean z).
- events      EventStudy, EventTwins: arrivals (oil palm first planted, coca jumping above 100 ha and
              doubling, mining royalties first paid, a first massacre after five years without one); each
              treated municipality gets the 3 nearest municipalities of its peer group with no such event in
              the window (on baseline population, rural share and the five sub-indices); outcomes Saber, net
              upper-secondary enrolment, dropout, homicide (Police), displacement, threats and extortion, from
              5 years before to 5 after, treated minus twins, relative to the year before.
- crops       CropBelts: the sugar-cane belt and the panela-cane municipalities against their twins, year by year,
              on violence, crime and education (sugar cane barely moves, so it has no arrival to study).
- subtopics   SubTopicIndices: organised crime, intimidation, common crime, armed conflict, sugar cane, oil palm,
              coca, mining and oil, the State's performance, corruption (decision 101), Saber (calendar A), permanence in
              school (decision 100).
- expectations ExpectationChecks: each relation of research/expectations.csv against the sign that was expected,
              in the country and within each law 617 category.
- armed       ArmedGroupPresence, PanelAssociations: CNMH events per municipality, year and family of presumed
              perpetrator; within-municipality associations of violence and education with the presence of each
              armed bloc, and of violence with the crop shares.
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
# what each arrival is followed on: education, and the violence and crime that the arrival may bring
EVENT_OUTCOMES = ["saber_global", "net_enrolment_upper", "dropout", "homicide_police", "displacement", "threats", "extortion"]
# outcomes of the crop belts and of the armed-group panel; conflict_victims is left out of the armed-group panel,
# because it counts the same CNMH events that mark the groups' presence
VIOLENCE_OUTCOMES = ["homicide_police", "displacement", "threats", "extortion", "kidnapping"]
EDUCATION_OUTCOMES = ["saber_global", "dropout", "net_enrolment_upper"]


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


def reference_periods(cur):
    """Each exam period and the calendar A period its z is measured against (decision 97): a calendar A period is
    its own reference; a calendar B period takes the latest calendar A period on the same scale, of its year or
    before (2014-1, still on the old scale, is read against 2013-2)."""
    p = frame(cur, "SELECT id period, year, calendar, scale FROM Education_Outcomes.ExamPeriods")
    a = p[p["calendar"] == "A"]

    def ref(r):
        if r["calendar"] == "A":
            return r["period"]
        c = a[(a["scale"] == r["scale"]) & (a["year"] <= r["year"])]
        return c["period"].max() if len(c) else np.nan
    p["reference"] = p.apply(ref, axis=1)
    assert p["reference"].notna().all(), "a calendar B period without a calendar A reference"
    p["reference"] = p["reference"].astype(int)
    return p


def students(cur):
    """Every taker with the z of the global score (ICFES's global since 2014-2, the five-test mean before), against
    the distribution of all takers of the calendar A reference period (decision 97). Calendar A takers are measured
    within their own period, as before; calendar B takers against calendar A, so the two calendars share one ruler."""
    s = frame(cur, """SELECT s.id, s.exam_period_id period, s.municipality_id, s.school_id, s.area, s.taker_type,
                             s.birth_year, s.residence_municipality_id, COALESCE(c.global_score, c.global_mean) score
                      FROM Education_Outcomes.Students s JOIN Education_Outcomes.StudentScores c ON c.student_id = s.id""")
    s["score"] = pd.to_numeric(s["score"], errors="coerce")
    p = reference_periods(cur)
    s = s.merge(p[["period", "calendar", "reference"]], on="period", how="left")
    stats = s.groupby("period")["score"].agg(ref_mean="mean", ref_sd="std")
    s = s.join(stats, on="reference")
    s["z"] = (s["score"] - s["ref_mean"]) / s["ref_sd"]
    s = s.drop(columns=["ref_mean", "ref_sd"])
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
    # calendar A only: it is the cohort's main exam, and the calendar B cohorts are too few to read alone (decision 97)
    d = s[s["calendar"] == "A"].dropna(subset=["birth_year", "residence_municipality_id", "z"]).copy()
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
    outcomes = ser[ser["measure"].isin(EVENT_OUTCOMES)].pivot_table(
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


def calendars(cur, s):
    """SaberCalendars (decision 97): calendar A and calendar B school takers per year and school sector, on the
    calendar A ruler; the schools with takers in both calendars; and the calendar B gap after school sector and
    household context."""
    sec = frame(cur, "SELECT id school_id, sector FROM Education_Outcomes.Schools")
    hh = frame(cur, "SELECT student_id id, income_bracket_id, mother_education, has_internet, has_computer, stratum "
                    "FROM Student_Context.StudentHousehold").set_index("id")
    d = s[s["in_school"]].dropna(subset=["z"]).merge(sec, on="school_id", how="left")
    d["year"] = d["period"] // 10
    n_cal = d.dropna(subset=["school_id"]).groupby(["year", "school_id"])["calendar"].nunique()
    both = n_cal[n_cal > 1].reset_index()[["year", "school_id"]].assign(both=True)
    d = d.merge(both, on=["year", "school_id"], how="left")
    d["both"] = d["both"].fillna(False).astype(bool)
    rows = []
    for (y, cal), g in d.groupby(["year", "calendar"]):
        for sector, h in (("all", g), ("OFICIAL", g[g["sector"] == "OFICIAL"]), ("NO_OFICIAL", g[g["sector"] == "NO_OFICIAL"])):
            if h.empty:
                continue
            known = h["sector"].notna().sum()
            rows.append({"year": int(y), "calendar": cal, "sector": sector, "takers": len(h),
                         "schools": h["school_id"].nunique(), "schools_both": h.loc[h["both"], "school_id"].nunique(),
                         "municipalities": h["municipality_id"].nunique(),
                         "private_share": (h["sector"] == "NO_OFICIAL").sum() / known if known else np.nan,
                         "raw_mean": h["score"].mean(), "mean_z": h["z"].mean(), "p10": h["z"].quantile(0.1),
                         "p50": h["z"].median(), "p90": h["z"].quantile(0.9), "gap_adjusted": np.nan})
    out = pd.DataFrame(rows)
    # calendar B minus calendar A within a year, after school sector and household context
    ctl = ["sector", "income_bracket_id", "mother_education", "has_internet", "has_computer", "stratum"]
    for y, g in d.groupby("year"):
        if g["calendar"].nunique() < 2:
            continue
        g = g.join(hh, on="id")
        X = pd.get_dummies(g[ctl].astype("string").fillna("na"), drop_first=True, dtype=float)
        X.insert(0, "calendar_b", (g["calendar"] == "B").astype(float).values)
        X.insert(0, "const", 1.0)
        beta, *_ = np.linalg.lstsq(X.values, g["z"].values, rcond=None)
        out.loc[(out["year"] == y) & (out["calendar"] == "B") & (out["sector"] == "all"), "gap_adjusted"] = beta[1]
    replace(cur, "SaberCalendars", out, ["year", "calendar", "sector", "takers", "schools", "schools_both", "municipalities",
                                         "private_share", "raw_mean", "mean_z", "p10", "p50", "p90", "gap_adjusted"])
    b = out[(out["calendar"] == "B") & (out["sector"] == "all")]
    print(f"  calendars: {len(out):,} rows; calendar B mean z against A {b['mean_z'].min():.2f} to {b['mean_z'].max():.2f}, "
          f"after context {b['gap_adjusted'].min():.2f} to {b['gap_adjusted'].max():.2f}")


def nearest(me, pool, cols, k=3):
    """The k municipalities of pool nearest to me on cols, standardised on the pool."""
    mu, sd = pool[cols].mean(), pool[cols].std().replace(0, 1)
    dist = np.sqrt((((pool[cols] - mu) / sd - ((me[cols] - mu) / sd).values) ** 2).sum(axis=1)).values
    idx = np.argsort(dist)[:k]
    return pool.iloc[idx]["municipality_id"].tolist(), dist[idx]


def baseline(cur):
    """Traits to match municipalities on: population, rural share and the sub-indices, per year."""
    sub = frame(cur, "SELECT municipality_id, year, theme, value FROM RelationsAndConclusions.SubIndices WHERE area = 'total'")
    peer = frame(cur, "SELECT municipality_id, year, peer_group, population FROM RelationsAndConclusions.PeerGroups")
    rural = frame(cur, "SELECT municipality_id, year, SUM(CASE WHEN area = 'rural' THEN population END) / SUM(population) rural_share "
                       "FROM RelationsAndConclusions.PopulationByArea GROUP BY 1, 2")
    base = sub.pivot_table(index=["municipality_id", "year"], columns="theme", values="value").reset_index()
    base = base.merge(peer, on=["municipality_id", "year"]).merge(rural, on=["municipality_id", "year"], how="left")
    base["log_pop"] = np.log(base["population"])
    return base


def crops(cur):
    """CropBelts: the sugar-cane belt (sugar cane planted on at least 1,000 ha in the median year, EVA) and the
    panela-cane municipalities (panela cane on at least a fifth of the planted area in the median year), each set
    against its 3 nearest municipalities of the same peer group with no such cane, matched on population,
    rural share and the State and education sub-indices of 2011, the first year with both (never on violence,
    which is the outcome). Year by year,
    the mean rate of the belt and of its twins for violence, crime and education."""
    ca = frame(cur, """SELECT a.municipality_id, a.year, c.name, a.planted FROM Territorial_Context.CropAreas a
                       JOIN Territorial_Context.Crops c ON c.id = a.crop_id""")
    tot = ca.groupby(["municipality_id", "year"])["planted"].sum().rename("total")
    w = ca[ca["name"].isin(["CANA DE AZUCAR", "CANA PANELERA"])].pivot_table(
        index=["municipality_id", "year"], columns="name", values="planted", aggfunc="sum").reindex(tot.index).fillna(0).join(tot)
    w["panela_share"] = w["CANA PANELERA"] / w["total"].where(w["total"] > 0)
    med = w.groupby("municipality_id").agg(sugar=("CANA DE AZUCAR", "median"), panela=("panela_share", "median"),
                                           sugar_max=("CANA DE AZUCAR", "max"))
    belts = {"sugar_cane": set(med.index[med["sugar"] >= 1000]),
             "panela_cane": set(med.index[(med["panela"] >= 0.2) & (med["sugar"] < 1000)])}
    clean = {"sugar_cane": set(med.index[med["sugar_max"] == 0]), "panela_cane": set(med.index[med["panela"].fillna(0) < 0.05])}
    base = baseline(cur)
    b = base[base["year"] == 2011]                            # the first year with the education sub-index
    traits = ["log_pop", "rural_share", "state", "education"]
    ser = frame(cur, "SELECT municipality_id, year, measure, rate FROM RelationsAndConclusions.MunicipalSeries WHERE area = 'total' "
                     "AND measure IN (" + ",".join(f"'{m}'" for m in VIOLENCE_OUTCOMES + ["conflict_victims"] + EDUCATION_OUTCOMES) + ")")
    rate = ser.set_index(["measure", "municipality_id", "year"])["rate"]
    rows, pairs = [], []
    for crop, treated in belts.items():
        pool_all = b[b["municipality_id"].isin(clean[crop])].dropna(subset=traits)
        for m in sorted(treated):
            me = b[b["municipality_id"] == m]
            if me.empty or me[traits].isna().any(axis=1).iloc[0]:
                continue
            pool = pool_all[pool_all["peer_group"] == me["peer_group"].iloc[0]]
            if len(pool) < 3:
                continue
            tw, _ = nearest(me, pool, traits)
            pairs.append((crop, m, tw))
        for outcome in VIOLENCE_OUTCOMES + ["conflict_victims"] + EDUCATION_OUTCOMES:
            if outcome not in rate.index.get_level_values(0):
                continue
            r = rate.loc[outcome]
            for y in sorted(r.index.get_level_values(1).unique()):
                t = [(r.get((m, y), np.nan), np.nanmean([r.get((x, y), np.nan) for x in tw])) for c, m, tw in pairs if c == crop]
                t = np.array([v for v in t if not np.isnan(v[0]) and not np.isnan(v[1])])
                if len(t) < 5:
                    continue
                diff = t[:, 0] - t[:, 1]
                rows.append((crop, outcome, int(y), t[:, 0].mean(), t[:, 1].mean(), diff.mean(), diff.std(ddof=1) / np.sqrt(len(diff)), len(diff)))
    out = pd.DataFrame(rows, columns=["crop", "outcome", "year", "treated", "twins", "diff", "se", "n"])
    replace(cur, "CropBelts", out, ["crop", "outcome", "year", "treated", "twins", "diff", "se", "n"])
    print(f"  crops: {dict((c, sum(1 for p in pairs if p[0] == c)) for c in belts)} matched municipalities; {len(out):,} crop-outcome-years")


FAMILIES = {"GUERRILLA": "guerrilla", "GRUPO PARAMILITAR": "paramilitary", "GRUPO POSDESMOVILIZACIÓN": "post_demobilisation",
            "AGENTE DEL ESTADO": "state_agent", "GRUPO ARMADO NO IDENTIFICADO": "unidentified", "DESCONOCIDO": "unidentified"}
BLOCS = {"farc": "guerrilla", "farc_dissidents": "guerrilla", "eln": "guerrilla", "guerrilla_other": "guerrilla",
         "paramilitary": "paramilitary_line", "post_demobilisation": "paramilitary_line",
         "state_agent": "state_agent", "unidentified": "unidentified", "other": "other"}


def family(perpetrator, group):
    """The families an event belongs to, from CNMH's presumed perpetrator (a mixed one, 'A - B', belongs to both) and,
    for the guerrilla, the group CNMH names."""
    out = set()
    for part in str(perpetrator).split(" - "):
        f = FAMILIES.get(part.strip(), "other")
        if f == "guerrilla":
            g = str(group or "").upper()
            f = ("farc_dissidents" if g.startswith("DISIDENCIA FARC") else "farc" if g == "FARC"
                 else "eln" if g in ("ELN", "DISIDENCIA ELN") else "guerrilla_other")
        out.add(f)
    return out


def fe_ols(df, y, xs, unit="municipality_id", time="year"):
    """Two-way fixed effects (municipality and year) by alternating demeaning; errors clustered by municipality."""
    import statsmodels.api as sm
    d = df[[unit, time, y] + xs].dropna().copy()
    cols = [y] + xs
    v = d[cols].astype(float)
    for _ in range(30):
        prev = v.copy()
        v = v - v.groupby(d[unit]).transform("mean")
        v = v - v.groupby(d[time]).transform("mean")
        if (v - prev).abs().max().max() < 1e-9:
            break
    keep = [x for x in xs if v[x].abs().sum() > 0]
    fit = sm.OLS(v[y], v[keep]).fit(cov_type="cluster", cov_kwds={"groups": d[unit]})
    return fit, len(d), d[unit].nunique(), df[y].mean()


def armed(cur):
    """ArmedGroupPresence: CNMH events per municipality, year and family of presumed perpetrator (FARC, FARC
    dissidents, ELN, other guerrilla, paramilitary, post-demobilisation group, agent of the State, unidentified,
    other); and PanelAssociations: within-municipality associations (municipality and year fixed effects) of each
    outcome with the presence of each bloc in the last three years (guerrilla; paramilitary and its successors;
    agents of the State; unidentified), and of violence with the crop shares (sugar cane, oil palm, coca)."""
    ev = frame(cur, """SELECT e.municipality_id, YEAR(e.day) year, p.name perpetrator, g.name grp, e.victims
                       FROM Physical_violence.ViolenceEvents e JOIN Physical_violence.Perpetrators p ON p.id = e.perpetrator_id
                       LEFT JOIN Physical_violence.PerpetratorGroups g ON g.id = e.perpetrator_group_id
                       WHERE e.day IS NOT NULL AND e.municipality_id IS NOT NULL AND YEAR(e.day) >= 1990""")
    ev["family"] = [sorted(family(p, g)) for p, g in zip(ev["perpetrator"], ev["grp"])]
    ev = ev.explode("family")
    pres = ev.groupby(["municipality_id", "year", "family"]).agg(events=("victims", "size"), victims=("victims", "sum")).reset_index()
    replace(cur, "ArmedGroupPresence", pres, ["municipality_id", "year", "family", "events", "victims"])

    ser = frame(cur, "SELECT municipality_id, year, measure, rate FROM RelationsAndConclusions.MunicipalSeries WHERE area = 'total'")
    wide = ser.pivot_table(index=["municipality_id", "year"], columns="measure", values="rate").reset_index()
    pres["bloc"] = pres["family"].map(BLOCS)
    blocs = ["guerrilla", "paramilitary_line", "state_agent", "unidentified"]
    yb = pres[pres["bloc"].isin(blocs)].groupby(["municipality_id", "year", "bloc"])["events"].sum().unstack(fill_value=0)
    rows = []
    grid = wide[["municipality_id", "year"]]
    for bl in blocs:                                          # present: at least one event in the year or the two before
        s_ = yb[bl] if bl in yb else pd.Series(dtype=float)
        lag = pd.concat([s_.rename(lambda y: y + k, level=1) for k in range(3)]).groupby(level=[0, 1]).sum() if len(s_) else s_
        grid = grid.join((lag > 0).astype(float).rename(bl), on=["municipality_id", "year"])
    grid[blocs] = grid[blocs].fillna(0)
    panel = wide.merge(grid, on=["municipality_id", "year"])
    panel = panel[(panel["year"] >= 2003) & (panel["year"] <= 2025)]
    for outcome in VIOLENCE_OUTCOMES + EDUCATION_OUTCOMES:
        if outcome not in panel:
            continue
        fit, n, k, mean = fe_ols(panel, outcome, blocs)
        rows += [("armed_presence", outcome, x, fit.params[x], fit.bse[x], n, k, mean) for x in fit.params.index]
    cp = wide[(wide["year"] >= 2007) & (wide["year"] <= 2024)].copy()
    cp["coca_share"] = cp["coca_share"].fillna(0)            # SIMCI lists only the municipalities with coca
    for outcome in VIOLENCE_OUTCOMES + ["conflict_victims"] + EDUCATION_OUTCOMES:
        if outcome not in cp:
            continue
        fit, n, k, mean = fe_ols(cp, outcome, ["cane_share", "palm_share", "coca_share"])
        rows += [("crops", outcome, x, fit.params[x], fit.bse[x], n, k, mean) for x in fit.params.index]
    out = pd.DataFrame(rows, columns=["analysis", "outcome", "regressor", "coef", "se", "n", "municipalities", "outcome_mean"])
    replace(cur, "PanelAssociations", out, ["analysis", "outcome", "regressor", "coef", "se", "n", "municipalities", "outcome_mean"])
    print(f"  armed: {len(pres):,} municipality-year-family rows ({pres['family'].value_counts().to_dict()}); "
          f"{len(out):,} panel associations")


# Sub-topic indices (decision 100): each is the mean z of its measures, within year, area and peer group, read so that
# higher means more of what the name says (more violence, more cane, better Saber, more permanence in school).
SUBTOPICS = {
    "organized_crime": ("Organised criminal action: homicide (Police), massacre victims, forced displacement",
                        [("homicide_police", 1), ("massacre_victims", 1), ("displacement", 1)]),
    "intimidation": ("Intimidation: threats and extortion", [("threats", 1), ("extortion", 1)]),
    "common_crime": ("Common criminal action: qualified theft and theft with weapons (mobile-phone theft pending, CRC)",
                     [("qualified_theft", 1), ("armed_theft_share", 1)]),
    "conflict": ("Armed conflict: CNMH victims, landmine victims, kidnapping",
                 [("conflict_victims", 1), ("landmine_victims", 1), ("kidnapping", 1)]),
    "sugar_cane": ("Sugar cane, share of planted area", [("cane_share", 1)]),
    "oil_palm": ("Oil palm, share of planted area", [("palm_share", 1)]),
    "coca": ("Coca, hectares per 1,000 ha", [("coca_share", 1)]),
    "mining_oil": ("Mining royalties and crude oil per inhabitant", [("royalties_pc", 1), ("crude_pc", 1)]),
    "state_performance": ("The State's performance: fiscal and municipal performance", [("fiscal_performance", 1), ("municipal_performance", 1)]),
    # what the control bodies found: it is detected corruption, and also control that works (decision 101)
    "corruption": ("Corruption as the record shows it: Fiscalia proceedings against the public administration, disciplinary "
                   "sanctions, school feeding awarded directly", [("public_admin_crimes", 1), ("sanctions", 1), ("school_feeding_direct", 1)]),
    "saber": ("Saber 11, calendar A", [("saber_global", 1)]),
    "school_permanence": ("Permanence in school: net upper-secondary enrolment, minus dropout", [("net_enrolment_upper", 1), ("dropout", -1)]),
}


def subtopics(cur):
    """SubTopicIndices: every sub-topic index per municipality and year (total area), when at least half its
    measures are present."""
    cat = frame(cur, "SELECT code, direction FROM RelationsAndConclusions.SeriesMeasures")
    direction = dict(zip(cat["code"], cat["direction"]))
    codes = sorted({m for _, ms in SUBTOPICS.values() for m, _ in ms})
    ser = frame(cur, "SELECT municipality_id, year, measure, z FROM RelationsAndConclusions.MunicipalSeries WHERE area = 'total' "
                     "AND measure IN (" + ",".join(f"'{c}'" for c in codes) + ")")
    ser["zr"] = ser["z"] * ser["measure"].map(lambda m: direction.get(m) or 1)   # undo the sign: z of the measure itself
    w = ser.pivot_table(index=["municipality_id", "year"], columns="measure", values="zr")
    rows = []
    for name, (_, ms) in SUBTOPICS.items():
        cols = [m for m, _ in ms if m in w]
        if not cols:
            continue
        v = pd.concat([w[m] * s for m, s in ms if m in w], axis=1)
        n = v.notna().sum(axis=1)
        val = v.mean(axis=1).where(n >= max(1, len(ms) / 2))
        rows.append(pd.DataFrame({"subtopic": name, "value": val, "measures": n}).dropna(subset=["value"]))
    out = pd.concat(rows).reset_index()
    replace(cur, "SubTopicIndices", out, ["municipality_id", "year", "subtopic", "value", "measures"])
    print(f"  subtopics: {len(out):,} rows; {out.groupby('subtopic').size().to_dict()}")


def bloc_presence(cur):
    """Each armed bloc present (an event in the year or the two before) per municipality and year (decision 98)."""
    pres = frame(cur, "SELECT municipality_id, year, family, events FROM RelationsAndConclusions.ArmedGroupPresence")
    pres["bloc"] = pres["family"].map(BLOCS)
    pres = pres[pres["bloc"].isin(["guerrilla", "paramilitary_line", "state_agent", "unidentified"])]
    lag = pd.concat([pres.assign(year=pres["year"] + k) for k in range(3)])
    return (lag.groupby(["municipality_id", "year", "bloc"])["events"].sum().unstack(fill_value=0) > 0).astype(float)


def verdict(expected, est, se):
    """as expected, not expected or no signal, for an expected sign: + or - (that sign), 0 (none), +0 (not negative),
    -0 (not positive). A signal is an estimate beyond 1.96 standard errors."""
    if est is None or se is None or np.isnan(est) or np.isnan(se) or se == 0:
        return "no data"
    sig = "+" if est > 1.96 * se else "-" if est < -1.96 * se else ""
    if expected in ("+", "-"):
        return "as expected" if sig == expected else "not expected" if sig else "no signal"
    if expected == "0":
        return "not expected" if sig else "as expected"
    if expected == "+0":
        return "not expected" if sig == "-" else "as expected"
    if expected == "-0":
        return "not expected" if sig == "+" else "as expected"
    return "no data"


def expectations(cur):
    """ExpectationChecks: each relation in research/expectations.csv, with the sign that was expected, checked in the
    whole country and within each law 617 category (decision 100).
    - Both sides change over time: two-way fixed effects (municipality and year), both sides standardised on their
      variation within municipalities (presence of an armed bloc stays 0/1), and at least 10 municipalities where the
      cause moves; errors clustered by municipality.
    - One side is the 2018 census (poverty): Spearman correlation across municipalities with the 2015-2022 mean of
      the other side; its standard error from Fisher's 1/sqrt(n-3), taken back to rho's scale (times 1 - rho^2)."""
    from pathlib import Path
    exp = pd.read_csv(Path(__file__).resolve().parents[2] / "research" / "expectations.csv", dtype=str).fillna("")
    sub = frame(cur, "SELECT municipality_id, year, subtopic, value FROM RelationsAndConclusions.SubTopicIndices")
    panel = sub.pivot_table(index=["municipality_id", "year"], columns="subtopic", values="value")
    panel.columns = [f"index:{c}" for c in panel.columns]
    ser = frame(cur, "SELECT municipality_id, year, measure, z FROM RelationsAndConclusions.MunicipalSeries WHERE area = 'total'")
    cat = frame(cur, "SELECT code, direction FROM RelationsAndConclusions.SeriesMeasures")
    direction = dict(zip(cat["code"], cat["direction"]))
    ser["zr"] = ser["z"] * ser["measure"].map(lambda m: direction.get(m) or 1)
    mz = ser.pivot_table(index=["municipality_id", "year"], columns="measure", values="zr")
    mz.columns = [f"measure:{c}" for c in mz.columns]
    panel = panel.join(mz, how="outer")
    bp = bloc_presence(cur)
    bp.columns = [f"armed:{c}" for c in bp.columns]
    panel = panel.join(bp, how="left")
    for c in bp.columns:
        panel[c] = panel[c].fillna(0)
    panel = panel.reset_index()
    panel = panel[(panel["year"] >= 2003) & (panel["year"] <= 2025)]
    census = frame(cur, "SELECT municipality_id, ipm, nbi FROM Structural_violence.Census2018Municipal")
    census.columns = ["municipality_id", "census:ipm", "census:nbi"]
    cats = frame(cur, "SELECT municipality_id, MAX(category) category FROM RelationsAndConclusions.PeerGroups GROUP BY 1")
    panel = panel.merge(cats, on="municipality_id", how="left")
    rows = []
    scopes = [("all", None)] + [(f"category {c}", c) for c in sorted(cats["category"].dropna().unique())]
    for _, e in exp.iterrows():
        x, y = e["cause"], e["effect"]
        for scope, c in scopes:
            d = panel if c is None else panel[panel["category"] == c]
            est = se = rho = np.nan
            n = 0
            method = "panel"
            try:
                if x.startswith("census:") or y.startswith("census:"):
                    method = "cross_section"
                    static, other = (x, y) if x.startswith("census:") else (y, x)
                    m = d[(d["year"] >= 2015) & (d["year"] <= 2022)].groupby("municipality_id")[other].mean().rename("v").reset_index() \
                        .merge(census[["municipality_id", static]], on="municipality_id").dropna()
                    n = len(m)
                    if n >= 10:
                        rho = m["v"].rank().corr(m[static].rank())
                        est, se = rho, (1 - rho ** 2) / np.sqrt(n - 3)        # Fisher's 1/sqrt(n-3), back on rho's scale
                else:
                    if x not in d or y not in d:
                        raise KeyError
                    dd = d[["municipality_id", "year", x, y]].dropna()
                    # standardised on their variation within municipalities, the only variation the model uses
                    for v in ([y] if x.startswith("armed:") else [x, y]):
                        within = dd[v] - dd.groupby("municipality_id")[v].transform("mean")
                        dd[v] = within / within.std() if within.std() > 0 else np.nan
                    moving = (dd.groupby("municipality_id")[x].std() > 0).sum()
                    if dd[x].notna().all() and dd[x].std() > 0 and moving >= 10:
                        fit, n, _, _ = fe_ols(dd, y, [x])
                        if x in fit.params:
                            est, se = fit.params[x], fit.bse[x]
                        rho = dd[x].rank().corr(dd[y].rank())
            except KeyError:
                pass
            rows.append((e["id"], scope, method, est, se, rho, n, verdict(e["expected"], est, se)))
    out = pd.DataFrame(rows, columns=["expectation_id", "scope", "method", "estimate", "se", "rho", "n", "verdict"])
    out = out.replace([np.inf, -np.inf], np.nan)
    replace(cur, "ExpectationChecks", out, ["expectation_id", "scope", "method", "estimate", "se", "rho", "n", "verdict"])
    a = out[out["scope"] == "all"]
    print(f"  expectations: {len(exp)} relations x {len(scopes)} scopes; whole country {a['verdict'].value_counts().to_dict()}")


def main():
    steps = sys.argv[1:] or ["selection", "small", "calendars", "cohorts", "events", "crops", "armed", "subtopics", "expectations",
                             "spatial", "networks", "breaks", "gaps", "variance"]
    with_students = ("selection", "small", "calendars", "cohorts", "gaps", "variance")
    db = connect()
    cur = db.cursor()
    s = students(cur) if set(steps) & set(with_students) else None
    for step in steps:
        fn = globals()[step]
        fn(cur, s) if step in with_students else fn(cur)
        db.commit()
    db.close()


if __name__ == "__main__":
    main()
