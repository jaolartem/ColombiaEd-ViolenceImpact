"""
Municipal series and sub-indices (decision 47): every measure per municipality, year and area, as a rate,
its annual change, and its position (z) within its peer group.

    python -m panel.analysis.series

Rules (the researcher's):
- Never a raw count: events and people per 100,000 inhabitants of the same area; money per inhabitant;
  land as a share of the municipality's area or of what it grows; indices and scores as they come.
- Peer groups: the municipality's law 617 category (Especial, 1-6; the one it held most often 2018-2024,
  2000 when that is all there is) crossed with its population band that year (< 10k, 10-20k, 20-50k,
  50-100k, 100-500k, > 500k). A cell with fewer than 15 municipalities in a year joins the next lower band
  of its category, and the lowest joins the next higher one.
- Urban and rural: where the source says where the facts happened, the measure is computed for the urban
  and the rural part against their own population, and its z is computed among urban parts or among rural
  parts of the same peer group.
- Position: z within year and peer group (mean 0, SD 1), signed so that higher is always worse for violence,
  crime and extraction, and better for the State's performance and for education, as `direction` says.
  Before the z, rates on small populations are smoothed (Marshall's empirical Bayes, panel.quality.eb_rates).
- Behaviour: the annual rate of change of the rate (or the difference for shares, indices and z).
- Sub-index of a theme: the mean of its measures' signed z, when at least half of them are present.

Loads RelationsAndConclusions.PeerGroups, SeriesMeasures, MunicipalSeries and SubIndices.
"""
import numpy as np
import pandas as pd

from panel.load_db import connect, load
from panel.quality import eb_rates

BANDS = [(0, 10_000, "<10k"), (10_000, 20_000, "10-20k"), (20_000, 50_000, "20-50k"), (50_000, 100_000, "50-100k"),
         (100_000, 500_000, "100-500k"), (500_000, 10**9, ">500k")]
MIN_CELL = 15
YEARS = (2000, 2025)

FISC = "RelationsAndConclusions.CriminalProceedings p JOIN RelationsAndConclusions.Crimes c ON c.id = p.crime_id"
CONSUMMATED = "p.grade IN ('none', 'aggravated', 'unknown')"
TD = "SELECT municipality_id, year, 'total' area, value v FROM Territorial_Context.MunicipalIndicators WHERE indicator_code = '{}'"

# code, theme, label, kind, direction (+1: higher is worse), has_area, SQL -> municipality_id, year, area, v [, base]
MEASURES = [
    # ---- violence
    ("homicide_ml", "violence", "Homicides (Medicina Legal) per 100,000", "rate", 1, False,
     "SELECT municipality_id, year, 'total' area, SUM(cases) v FROM RelationsAndConclusions.ViolenceCases WHERE indicator_id = 1 GROUP BY 1, 2"),
    ("homicide_police", "violence", "Homicides (Police) per 100,000", "rate", 1, False,
     "SELECT municipality_id, YEAR(day) year, 'total' area, SUM(cases) v FROM RelationsAndConclusions.PoliceDailyCases WHERE indicator_id = 1 GROUP BY 1, 2"),
    ("homicide_fiscalia", "violence", "Homicide proceedings, consummated (Fiscalia) per 100,000", "rate", 1, True,
     f"SELECT p.municipality_id, p.year, p.area, SUM(p.processes) v FROM {FISC} WHERE c.article = 103 AND {CONSUMMATED} GROUP BY 1, 2, 3"),
    ("conflict_victims", "violence", "Victims of armed-conflict events (CNMH) per 100,000", "rate", 1, False,
     "SELECT municipality_id, YEAR(day) year, 'total' area, SUM(victims) v FROM Physical_violence.ViolenceEvents WHERE day IS NOT NULL GROUP BY 1, 2"),
    ("massacre_victims", "violence", "Massacre victims (CNMH) per 100,000", "rate", 1, False,
     "SELECT municipality_id, YEAR(day) year, 'total' area, SUM(victims) v FROM Physical_violence.ViolenceEvents WHERE modality_code = 'MA' AND day IS NOT NULL GROUP BY 1, 2"),
    ("displacement", "violence", "Forced displacement proceedings (Fiscalia) per 100,000", "rate", 1, True,
     f"SELECT p.municipality_id, p.year, p.area, SUM(p.processes) v FROM {FISC} WHERE c.article = 180 AND {CONSUMMATED} GROUP BY 1, 2, 3"),
    ("threats", "violence", "Threats (Police) per 100,000", "rate", 1, False,
     "SELECT r.municipality_id, YEAR(r.day) year, 'total' area, SUM(r.cases) v FROM RelationsAndConclusions.PoliceRecords r "
     "JOIN RelationsAndConclusions.PoliceCrimes c ON c.id = r.crime_id WHERE c.code = 'threats' GROUP BY 1, 2"),
    ("sexual_violence", "violence", "Sexual violence (Medicina Legal) per 100,000", "rate", 1, False,
     "SELECT municipality_id, year, 'total' area, SUM(cases) v FROM RelationsAndConclusions.ViolenceCases WHERE indicator_id = 6 GROUP BY 1, 2"),
    ("intrafamily_violence", "violence", "Intra-family violence (Medicina Legal) per 100,000", "rate", 1, False,
     "SELECT municipality_id, year, 'total' area, SUM(cases) v FROM RelationsAndConclusions.ViolenceCases WHERE indicator_id IN (3, 4) GROUP BY 1, 2"),
    ("landmine_victims", "violence", "Landmine victims (Descontamina) per 100,000", "rate", 1, False,
     "SELECT municipality_id, year, 'total' area, COUNT(*) v FROM Physical_violence.LandmineVictims GROUP BY 1, 2"),
    ("kidnapping", "violence", "Kidnapping (Police) per 100,000", "rate", 1, False,
     "SELECT r.municipality_id, YEAR(r.day) year, 'total' area, SUM(r.cases) v FROM RelationsAndConclusions.PoliceRecords r "
     "JOIN RelationsAndConclusions.PoliceCrimes c ON c.id = r.crime_id WHERE c.code LIKE 'kidnapping%' GROUP BY 1, 2"),
    # ---- urban crime
    ("qualified_theft", "crime", "Qualified theft proceedings (Fiscalia, art. 240) per 100,000", "rate", 1, True,
     f"SELECT p.municipality_id, p.year, p.area, SUM(p.processes) v FROM {FISC} WHERE c.article = 240 AND {CONSUMMATED} GROUP BY 1, 2, 3"),
    ("extortion", "crime", "Extortion (Police) per 100,000", "rate", 1, False,
     "SELECT r.municipality_id, YEAR(r.day) year, 'total' area, SUM(r.cases) v FROM RelationsAndConclusions.PoliceRecords r "
     "JOIN RelationsAndConclusions.PoliceCrimes c ON c.id = r.crime_id WHERE c.code = 'extortion' GROUP BY 1, 2"),
    ("armed_theft_share", "crime", "Share of theft (commerce, homes, vehicles) with a firearm or blade (Police)", "share", 1, False,
     "SELECT r.municipality_id, YEAR(r.day) year, 'total' area, "
     "SUM(CASE WHEN w.name LIKE 'ARMA%' OR w.name IN ('CORTANTES', 'PUNZANTES', 'CORTOPUNZANTES') THEN r.cases ELSE 0 END) v, "
     "SUM(CASE WHEN w.name NOT IN ('NO REPORTADO', 'NO REGISTRADO EN LA FUENTE') THEN r.cases ELSE 0 END) base "
     "FROM RelationsAndConclusions.PoliceRecords r JOIN RelationsAndConclusions.PoliceCrimes c ON c.id = r.crime_id "
     "JOIN RelationsAndConclusions.Weapons w ON w.id = r.weapon_id WHERE c.code IN ('theft_commerce', 'theft_residences', 'theft_cars', 'theft_motorcycles') GROUP BY 1, 2"),
    # ---- the State
    ("fiscal_performance", "state", "Fiscal performance index (DNP; old index to 2019, new from 2020)", "index", -1, False,
     "SELECT municipality_id, year, 'total' area, value v FROM Territorial_Context.MunicipalIndicators "
     "WHERE (indicator_code = '070100007' AND year <= 2019) OR (indicator_code = '070130012' AND year >= 2020)"),
    ("municipal_performance", "state", "Municipal performance measure MDM (DNP)", "index", -1, False, TD.format("080010008")),
    ("public_admin_crimes", "state", "Crimes against the public administration (Fiscalia) per 100,000", "rate", 1, False,
     f"SELECT p.municipality_id, p.year, 'total' area, SUM(p.processes) v FROM {FISC} JOIN RelationsAndConclusions.PenalCodeChapters h ON h.id = c.chapter_id "
     "JOIN RelationsAndConclusions.PenalCodeTitles t ON t.id = h.title_id WHERE t.name LIKE '%Administracion Publica%' GROUP BY 1, 2"),
    ("sanctions", "state", "Disciplinary sanctions in force, by year of effect (Procuraduria) per 100,000", "rate", 1, False,
     "SELECT facts_municipality_id municipality_id, YEAR(effective) year, 'total' area, COUNT(*) v FROM State_Action.Sanctions "
     "WHERE facts_municipality_id IS NOT NULL AND effective IS NOT NULL AND role <> 'MIEMBRO DE LA FUERZA PUBLICA' GROUP BY 1, 2"),
    ("school_feeding_direct", "state", "Share of school-feeding value awarded directly (SECOP)", "share", 1, False,
     "SELECT e.municipality_id, YEAR(c.signed) year, 'total' area, SUM(CASE WHEN m.kind = 'direct_award' THEN c.value ELSE 0 END) v, SUM(c.value) base "
     "FROM Territorial_Context.SchoolServiceContracts c JOIN Territorial_Context.ContractingEntities e ON e.nit = c.entity_nit "
     "JOIN Territorial_Context.ContractModalities m ON m.id = c.modality_id WHERE c.service = 'school_feeding' AND c.value > 0 "
     "AND e.municipality_id IS NOT NULL AND e.level LIKE 'TERRITORIAL%' GROUP BY 1, 2"),
    # ---- productive structure
    ("palm_share", "production", "Oil palm, share of planted area (EVA)", "share", 1, False,
     "SELECT a.municipality_id, a.year, 'total' area, SUM(CASE WHEN c.name = 'PALMA DE ACEITE' THEN a.planted ELSE 0 END) v, SUM(a.planted) base "
     "FROM Territorial_Context.CropAreas a JOIN Territorial_Context.Crops c ON c.id = a.crop_id GROUP BY 1, 2"),
    ("cane_share", "production", "Sugar cane, share of planted area (EVA)", "share", 1, False,
     "SELECT a.municipality_id, a.year, 'total' area, SUM(CASE WHEN c.name = 'CANA DE AZUCAR' THEN a.planted ELSE 0 END) v, SUM(a.planted) base "
     "FROM Territorial_Context.CropAreas a JOIN Territorial_Context.Crops c ON c.id = a.crop_id GROUP BY 1, 2"),
    ("coca_share", "production", "Coca, hectares per 1,000 ha of municipal area (SIMCI)", "per_area", 1, False,
     "SELECT municipality_id, year, 'total' area, hectares v FROM Territorial_Context.CocaCultivation"),
    ("royalties_pc", "production", "Mining royalties paid, pesos per inhabitant (ANM)", "per_capita", 1, False,
     "SELECT municipality_id, year, 'total' area, SUM(royalties) v FROM Territorial_Context.MiningRoyalties GROUP BY 1, 2"),
    ("crude_pc", "production", "Crude oil, barrels per inhabitant (ANH)", "per_capita", 1, False,
     "SELECT municipality_id, year, 'total' area, SUM(volume) v FROM Territorial_Context.HydrocarbonProduction WHERE product = 'crude' GROUP BY 1, 2"),
    ("primary_share", "production", "Primary activities, share of value added (DANE)", "index", 1, False, TD.format("120210008")),
    # ---- education
    # calendar A only (decision 97): most schools sit in one calendar, and nine in ten takers sit in calendar A
    ("saber_global", "education", "Saber 11 global score, calendar A, z within the exam period", "score", -1, False,
     "SELECT m.municipality_id, m.exam_period_id DIV 10 year, 'total' area, SUM(m.global_z * m.students) / SUM(m.students) v, "
     "SUM(m.students) base FROM Education_Outcomes.MunicipalScoresMicro m JOIN Education_Outcomes.ExamPeriods e ON e.id = m.exam_period_id "
     "WHERE e.calendar = 'A' AND m.global_z IS NOT NULL GROUP BY 1, 2"),
    ("saber_participation", "education", "Saber 11 school takers per grade-11 pupil (MEN)", "share", -1, False,
     "SELECT s.municipality_id, s.year, 'total' area, s.takers v, e.enrolled base FROM "
     "(SELECT municipality_id, exam_period_id DIV 10 year, COUNT(*) takers FROM Education_Outcomes.Students "
     " WHERE exam_period_id >= 20190 AND (taker_type IS NULL OR taker_type LIKE 'ESTUDIANTE%') GROUP BY 1, 2) s "
     "JOIN (SELECT municipality_id, year, SUM(enrolled) enrolled FROM Education_Outcomes.UpperSecondaryEnrolment WHERE grade = '11' GROUP BY 1, 2) e "
     "ON e.municipality_id = s.municipality_id AND e.year = s.year"),
    ("net_enrolment_upper", "education", "Net enrolment, upper secondary (MEN)", "index", -1, False,
     "SELECT municipality_id, year, 'total' area, net_enrolment_upper_secondary v FROM Education_Outcomes.EnrolmentAndDropout"),
    ("dropout", "education", "Dropout rate (MEN)", "index", 1, False,
     "SELECT municipality_id, year, 'total' area, dropout v FROM Education_Outcomes.EnrolmentAndDropout"),
    ("official_share", "education", "Official establishments, share of all (MEN directory)", "share", 0, False,
     "SELECT s.municipality_id, y.year, 'total' area, SUM(y.sector = 'OFICIAL') v, COUNT(*) base FROM Education_Outcomes.SchoolYears y "
     "JOIN Education_Outcomes.Schools s ON s.id = y.school_id GROUP BY 1, 2"),
]


def frame(cur, sql):
    cur.execute(sql)
    df = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
    for c in df.columns:                              # SUM and AVG come back as Decimal
        if df[c].dtype == object and df[c].map(lambda v: type(v).__name__ == "Decimal").any():
            df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df


def peer_groups(cur):
    cat = frame(cur, """SELECT i.municipality_id, i.year, c.label FROM Territorial_Context.MunicipalIndicators i
                        JOIN Territorial_Context.TerriDataCategories c ON c.id = i.category_id WHERE i.indicator_code = '010010006'""")
    recent = cat[cat["year"] >= 2018]
    mode = recent.groupby("municipality_id")["label"].agg(lambda s: s.value_counts().index[0])
    first = cat[cat["year"] == 2000].set_index("municipality_id")["label"]
    category = mode.combine_first(first)
    pop = frame(cur, f"SELECT municipality_id, year, population FROM RelationsAndConclusions.Population WHERE year BETWEEN {YEARS[0]} AND {YEARS[1]}")
    pop["category"] = pop["municipality_id"].map(category).fillna("6")
    pop.loc[pop["municipality_id"] == 11001, "category"] = "Especial"
    pop["band"] = pd.cut(pop["population"], [b[0] for b in BANDS] + [BANDS[-1][1]], labels=[b[2] for b in BANDS], right=False).astype(str)
    order = [b[2] for b in BANDS]
    pop["group_band"] = pop["band"]
    for (y, c), g in pop.groupby(["year", "category"]):
        bands = g["band"].value_counts().reindex(order, fill_value=0)
        mapping = {b: b for b in order}
        present = [b for b in order if bands[b] > 0]
        cells = {b: [b] for b in present}
        changed = True
        while changed and len(cells) > 1:
            changed = False
            for b in list(cells):
                n = sum(bands[x] for x in cells[b])
                if n < MIN_CELL:
                    keys = list(cells)
                    i = keys.index(b)
                    target = keys[i - 1] if i > 0 else keys[i + 1]
                    cells[target] += cells.pop(b)
                    changed = True
                    break
        for head, members in cells.items():
            label = members[0] if len(members) == 1 else f"{min(members, key=order.index)}..{max(members, key=order.index)}"
            for m in members:
                mapping[m] = label
        idx = g.index
        pop.loc[idx, "group_band"] = g["band"].map(mapping)
    pop["peer_group"] = "cat " + pop["category"] + " | " + pop["group_band"]
    return pop


def zscore(s):
    sd = s.std(ddof=0)
    return (s - s.mean()) / sd if sd and sd > 0 else s * 0


def main():
    db = connect()
    cur = db.cursor()
    groups = peer_groups(cur)
    print(f"  peer groups: {groups.groupby('year')['peer_group'].nunique().describe()[['min', 'max']].to_dict()} per year; "
          f"{groups['municipality_id'].nunique():,} municipalities")
    popt = groups[["municipality_id", "year", "population"]].assign(area="total")
    popa = frame(cur, f"SELECT municipality_id, year, area, population FROM RelationsAndConclusions.PopulationByArea WHERE year BETWEEN {YEARS[0]} AND {YEARS[1]}")
    pop = pd.concat([popt, popa], ignore_index=True)
    areas = frame(cur, "SELECT municipality_id, area_ha FROM RelationsAndConclusions.MunicipalAreas")
    peer = groups.set_index(["municipality_id", "year"])["peer_group"]

    rows = []
    for code, theme, label, kind, direction, has_area, sql in MEASURES:
        d = frame(cur, sql)
        if not len(d):
            print(f"  {code:<24} no data")
            continue
        d["v"] = pd.to_numeric(d["v"], errors="coerce").astype(float)
        if "base" in d:
            d["base"] = pd.to_numeric(d["base"], errors="coerce").astype(float)
        d = d[(d["year"] >= YEARS[0]) & (d["year"] <= YEARS[1])]
        d["area"] = d["area"].replace({"unknown": "total"})
        if has_area:                                   # the total of a measure with areas: every area together
            tot = d.groupby(["municipality_id", "year"], as_index=False)["v"].sum().assign(area="total")
            d = pd.concat([d[d["area"].isin(["urban", "rural"])], tot], ignore_index=True)
        d = d.groupby(["municipality_id", "year", "area"], as_index=False).agg(
            v=("v", "sum"), **({"base": ("base", "sum")} if "base" in d else {}))
        # municipality-years of the measure's coverage with no record are zero events, not missing
        if kind == "rate":
            years = range(int(d["year"].min()), int(d["year"].max()) + 1)
            full = pop[pop["year"].isin(years)][["municipality_id", "year", "area"]]
            full = full[full["area"].isin(d["area"].unique())]
            d = full.merge(d, on=["municipality_id", "year", "area"], how="left").fillna({"v": 0})
        d = d.merge(pop, on=["municipality_id", "year", "area"], how="left")
        if kind == "rate":
            d = d[d["population"] > 0]
            d["rate"] = d["v"] / d["population"] * 1e5
            d["peer"] = d.set_index(["municipality_id", "year"]).index.map(peer)
            sm, w, ref = eb_rates(d.rename(columns={"v": "cases", "population": "person_years"}), ["year", "area"])
            d["smoothed"] = sm * 1e5
        elif kind == "per_capita":
            d = d[d["population"] > 0]
            d["rate"] = d["v"] / d["population"]
            d["smoothed"] = d["rate"]
        elif kind == "per_area":
            d = d.merge(areas, on="municipality_id", how="left")
            d["rate"] = d["v"] / d["area_ha"] * 1000
            d["smoothed"] = d["rate"]
        elif kind == "share":
            d = d[d["base"] > 0]
            d["rate"] = d["v"] / d["base"]
            d["smoothed"] = d["rate"]
        else:
            d["rate"] = d["v"]
            d["smoothed"] = d["rate"]
        d["peer"] = d.set_index(["municipality_id", "year"]).index.map(peer)
        d = d.dropna(subset=["peer", "smoothed"])
        d["z"] = d.groupby(["year", "area", "peer"])["smoothed"].transform(zscore) * (direction if direction else 1)
        d = d.sort_values(["municipality_id", "area", "year"])
        prev = d.groupby(["municipality_id", "area"])["rate"].shift()
        gap = d["year"] - d.groupby(["municipality_id", "area"])["year"].shift()
        if kind in ("rate", "per_capita", "per_area"):
            d["change"] = ((d["rate"] - prev) / prev).where((gap == 1) & (prev > 0))
        else:
            d["change"] = (d["rate"] - prev).where(gap == 1)
        d["measure"] = code
        rows.append(d[["municipality_id", "year", "area", "measure", "v", "rate", "smoothed", "z", "change"]])
        print(f"  {code:<24} {d['year'].min()}-{d['year'].max()}  {len(d):>8,} rows  {d['municipality_id'].nunique():>5,} municipalities", flush=True)
    s = pd.concat(rows, ignore_index=True).rename(columns={"v": "value"})
    s = s.replace([np.inf, -np.inf], np.nan)
    catalog = pd.DataFrame([(c, t, l, k, d, int(a)) for c, t, l, k, d, a, _ in MEASURES],
                           columns=["code", "theme", "label", "kind", "direction", "has_area"])
    n_theme = catalog[catalog["direction"] != 0].groupby("theme").size()
    sub = s.merge(catalog[["code", "theme", "direction"]], left_on="measure", right_on="code")
    sub = sub[sub["direction"] != 0].groupby(["municipality_id", "year", "area", "theme"]).agg(value=("z", "mean"), measures=("z", "count")).reset_index()
    sub = sub[sub["measures"] >= np.ceil(sub["theme"].map(n_theme) / 2)]
    print(f"  series {len(s):,} rows; sub-indices {len(sub):,} rows")

    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("SubIndices", "MunicipalSeries", "SeriesMeasures", "PeerGroups"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.PeerGroups", groups,
         ["municipality_id", "year", "category", "band", "peer_group", "population"])
    load(cur, "RelationsAndConclusions.SeriesMeasures", catalog, ["code", "theme", "label", "kind", "direction", "has_area"])
    load(cur, "RelationsAndConclusions.MunicipalSeries", s,
         ["municipality_id", "year", "area", "measure", "value", "rate", "smoothed", "z", "change"])
    load(cur, "RelationsAndConclusions.SubIndices", sub, ["municipality_id", "year", "area", "theme", "value", "measures"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
