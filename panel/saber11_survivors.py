"""
Who reaches Saber 11, and the four questions about inheritance asked without the survivor bias: those who sit the
exam are those who stayed in school, so any reading of takers alone describes survivors.

    python -m panel.saber11_survivors [arrival context mother father resilience]

What is combined and why it can be combined:

- Takers: Education_Outcomes.Students (school students only, decision 108), by the municipality where they live
  (residence_municipality_id) or, when not recorded (1996-2005), where the school is; both calendars of a year.
  Age = exam year - birth year; where the birth year is not loaded (1996-1999) the file's ESTU_EDAD
  (output/saber11/answers). Grade 11 is normally sat at 16-17, and the year difference reads one year high for
  those born late in the year (the mode is 17). On time: 17 or younger. One year late: 18. Over age: 19 or older
  (two or more years behind).
- Cohort: RelationsAndConclusions.PopulationBySexAge, DANE population by single year of age per municipality and
  year; the cohort of a year is the mean of those aged 16 and 17. Same DIVIPOLA code as the students.
- Rates over the cohort, not over the takers: on time = on-time takers / cohort; over age = over-age takers /
  cohort; not reaching = 1 - all takers / cohort (0 when migration into the municipality makes it negative; those
  municipalities are flagged). Over-age share among takers is kept too, to show how it misleads.

1. context (arrival.csv, context.csv): those rates against the municipality's setting (RelationsAndConclusions
   SubTopicIndices: coca, conflict, mining and oil, oil palm, sugar cane, organised crime, the State's performance;
   DANE census 2018 poverty and rural share), mean of 2015-2019, Spearman correlations weighted equally.
2. mother: is mother's education still tied to the score among students of the same school? Gap between a
   university-educated mother and one with primary or less, in standard deviations of the score, without and with
   school fixed effects, per second-semester period; and by tercile of how many of the cohort reach the exam
   (where few arrive, those who do are more selected).
3. father: the same gap where the father is absent from the answers ("no aplica" in his education or work) and
   where he is present (2017-2025, the years with that answer).
4. resilience: per municipality, students whose mother has primary education or less who score above the national
   median of their period, counted over the cohort's expected children of such homes (cohort x census share of
   households with low educational attainment), so a place does not look good only because few poor children
   arrive. 2015-2019 and 2022-2025 second semesters together.

Mother's and father's education come in four levels from research/ses_crosswalk.csv (decision 109). Score: mean of
the four tests every period has, as z within the period. Writes output/saber11/survivors/*.csv.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from panel.load_db import connect

OUT = Path("output/saber11/survivors")
ITEMS = Path("output/saber11/ses/items")
ANSWERS = Path("output/saber11/answers")
SUBTOPICS = ["coca", "conflict", "mining_oil", "oil_palm", "sugar_cane", "organized_crime", "state_performance"]
WINDOW = range(2015, 2020)


def q(db, sql):
    return pd.read_sql(sql, db)


def takers(db, period):
    s = q(db, f"""SELECT s.id, s.school_id, COALESCE(s.residence_municipality_id, s.municipality_id) muni,
                         s.birth_year, (c.math + c.critical_reading + c.social_citizenship + c.natural_sciences) / 4 score
                  FROM Education_Outcomes.Students s JOIN Education_Outcomes.StudentScores c ON c.student_id = s.id
                  WHERE s.exam_period_id = {period}""")
    s["age"] = period // 10 - s["birth_year"]
    if s["age"].notna().mean() < 0.5:
        a = pd.read_parquet(ANSWERS / f"{period}.parquet")
        if "ESTU_EDAD" in a:
            a = a[["ESTU_CONSECUTIVO", "ESTU_EDAD"]].assign(id=lambda x: x["ESTU_CONSECUTIVO"].astype(str))
            s = s.drop(columns="age").merge(a[["id", "ESTU_EDAD"]], on="id", how="left")
            s["age"] = pd.to_numeric(s.pop("ESTU_EDAD"), errors="coerce")
    s.loc[(s["age"] < 12) | (s["age"] > 80), "age"] = np.nan
    s["z"] = (s["score"] - s["score"].mean()) / s["score"].std()
    return s


def periods(db):
    return sorted(q(db, "SELECT DISTINCT exam_period_id p FROM Education_Outcomes.Students")["p"])


def arrival(db):
    rows = []
    for p in periods(db):
        s = takers(db, p)
        s["year"] = p // 10
        s["on_time"], s["one_late"], s["over_age"] = s["age"] <= 17, s["age"] == 18, s["age"] >= 19
        rows.append(s.groupby(["muni", "year"]).agg(takers=("id", "size"), on_time=("on_time", "sum"),
                                                    one_late=("one_late", "sum"), over_age=("over_age", "sum"),
                                                    age_known=("age", "count")).reset_index())
        print(f"  arrival {p}", flush=True)
    a = pd.concat(rows).groupby(["muni", "year"]).sum().reset_index()
    pop = q(db, "SELECT municipality_id muni, year, SUM(population) / 2 cohort FROM RelationsAndConclusions.PopulationBySexAge "
                "WHERE age_from IN (16, 17) GROUP BY 1, 2")
    a = a.merge(pop, on=["muni", "year"], how="left")
    a["reach"] = a["takers"] / a["cohort"]
    a["on_time_rate"] = a["on_time"] / a["cohort"]
    a["one_late_rate"] = a["one_late"] / a["cohort"]
    a["over_age_rate"] = a["over_age"] / a["cohort"]
    a["not_reaching"] = (1 - a["reach"]).clip(lower=0)
    a["inflow"] = a["reach"] > 1.1          # more takers than young people: students come from elsewhere
    a["over_age_among_takers"] = a["over_age"] / a["age_known"]
    OUT.mkdir(parents=True, exist_ok=True)
    a.to_csv(OUT / "arrival.csv", index=False)
    return a


def context(db):
    a = pd.read_csv(OUT / "arrival.csv")
    a = a[a["year"].isin(WINDOW) & ~a["inflow"]]
    m = a.groupby("muni")[["reach", "on_time_rate", "one_late_rate", "over_age_rate", "not_reaching",
                           "over_age_among_takers"]].mean()
    st = q(db, "SELECT municipality_id muni, subtopic, AVG(value) v FROM RelationsAndConclusions.SubTopicIndices "
               f"WHERE year BETWEEN {WINDOW.start} AND {WINDOW.stop - 1} GROUP BY 1, 2")
    st = st[st["subtopic"].isin(SUBTOPICS)].pivot(index="muni", columns="subtopic", values="v")
    census = q(db, "SELECT municipality_id muni, ipm, dep_low_educational_attainment low_education "
                   "FROM structural_violence.Census2018Municipal").set_index("muni")
    rural = q(db, "SELECT municipality_id muni, SUM(CASE WHEN area <> 'urban' THEN population END) / SUM(population) rural "
                  "FROM RelationsAndConclusions.PopulationByArea WHERE year = 2018 GROUP BY 1").set_index("muni")
    d = m.join(st, how="left").join(census, how="left").join(rural, how="left")
    d.to_csv(OUT / "context_municipal.csv")
    outcomes = ["reach", "on_time_rate", "one_late_rate", "over_age_rate", "not_reaching", "over_age_among_takers"]
    setting = [c for c in d.columns if c not in outcomes]
    corr = pd.DataFrame({o: [d[[o, s]].dropna().corr(method="spearman").iloc[0, 1] for s in setting] for o in outcomes},
                        index=setting)
    n = pd.Series({s: d[[s]].dropna().shape[0] for s in setting}, name="municipalities")
    corr.join(n).round(3).to_csv(OUT / "context.csv")
    print(corr.join(n).round(2).to_string())


def mother_frame(db, period):
    s = takers(db, period)
    f = ITEMS / f"{period}.parquet"
    have = set(pq.read_schema(f).names)
    it = pd.read_parquet(f, columns=[c for c in ("ESTU_CONSECUTIVO", "edu_mother", "edu_father") if c in have])
    for c in ("edu_mother", "edu_father"):          # a period without the question gets it as missing
        if c not in it:
            it[c] = np.nan
    it["id"] = it["ESTU_CONSECUTIVO"].astype(str)
    s = s.merge(it[["id", "edu_mother", "edu_father"]], on="id", how="inner")
    return s.dropna(subset=["z", "edu_mother"])


def gap(d, fe=None):
    """University-educated mother minus primary or less (z), with the four levels as dummies; fe = within school."""
    X = pd.get_dummies(d["edu_mother"].astype(int), prefix="m", dtype=float).drop(columns="m_0", errors="ignore")
    y = d["z"].astype(float)
    if fe is not None:
        X = X - X.groupby(d[fe]).transform("mean")
        y = y - y.groupby(d[fe]).transform("mean")
    if "m_3" not in X or len(d) < 50:
        return np.nan
    beta, *_ = np.linalg.lstsq(X.to_numpy(), y.to_numpy(), rcond=None)
    return float(beta[list(X.columns).index("m_3")])


def mother(db):
    arr = pd.read_csv(OUT / "arrival.csv")
    rows = []
    for p in [p for p in periods(db) if p % 10 == 2]:
        d = mother_frame(db, p).dropna(subset=["school_id"])
        d = d[d.groupby("school_id")["id"].transform("size") >= 10]
        reach = arr[arr["year"] == p // 10].set_index("muni")["reach"]
        d["reach"] = d["muni"].map(reach)
        row = dict(period=p, students=len(d), gap=gap(d), gap_within_school=gap(d, "school_id"))
        terc = pd.qcut(d["reach"].rank(method="first"), 3, labels=["llegan pocos", "medio", "llegan muchos"])
        for t, g in d.groupby(terc, observed=True):
            row[f"within_school_{t}"] = gap(g, "school_id")
        rows.append(row)
        print(f"  mother {p}: gap {row['gap']:.2f} within school {row['gap_within_school']:.2f}", flush=True)
    pd.DataFrame(rows).round(3).to_csv(OUT / "mother_within_school.csv", index=False)


def father(db):
    rows = []
    for p in [p for p in periods(db) if p % 10 == 2 and p >= 20172]:
        d = mother_frame(db, p).dropna(subset=["school_id"])
        a = pd.read_parquet(ANSWERS / f"{p}.parquet", columns=["ESTU_CONSECUTIVO", "FAMI_EDUCACIONPADRE",
                                                                "FAMI_TRABAJOLABORPADRE"])
        a["id"] = a["ESTU_CONSECUTIVO"].astype(str)
        absent = (a["FAMI_EDUCACIONPADRE"].astype("string").str.lower().str.strip().eq("no aplica")
                  | a["FAMI_TRABAJOLABORPADRE"].astype("string").str.lower().str.strip().eq("no aplica"))
        d["father_absent"] = d["id"].map(dict(zip(a["id"], absent))).fillna(False)
        row = dict(period=p, students=len(d), father_absent_share=d["father_absent"].mean())
        for name, g in d.groupby("father_absent"):
            k = "absent" if name else "present"
            row[f"gap_{k}"] = gap(g)
            row[f"gap_within_school_{k}"] = gap(g, "school_id")
            row[f"mean_z_{k}"] = g["z"].mean()
        rows.append(row)
        print(f"  father {p}: absent {row['father_absent_share']:.1%}", flush=True)
    pd.DataFrame(rows).round(3).to_csv(OUT / "father_absent.csv", index=False)


def resilience(db):
    arr = pd.read_csv(OUT / "arrival.csv")
    census = q(db, "SELECT municipality_id muni, dep_low_educational_attainment low_education "
                   "FROM structural_violence.Census2018Municipal")
    years = list(range(2015, 2020)) + list(range(2022, 2026))
    parts = []
    for p in [y * 10 + 2 for y in years]:
        d = mother_frame(db, p)
        d["above_median"] = d["z"] > d["z"].median()
        low = d[d["edu_mother"] == 0]
        parts.append(low.groupby("muni").agg(low_takers=("id", "size"), low_above=("above_median", "sum"))
                        .assign(year=p // 10).reset_index())
        print(f"  resilience {p}", flush=True)
    r = pd.concat(parts).merge(arr[["muni", "year", "cohort", "inflow"]], on=["muni", "year"], how="left")
    r = r.groupby("muni").agg(low_takers=("low_takers", "sum"), low_above=("low_above", "sum"),
                              cohort=("cohort", "sum"), inflow=("inflow", "mean")).reset_index()
    r = r.merge(census, on="muni", how="left")
    r["expected_low_children"] = r["cohort"] * r["low_education"] / 100
    r["among_takers"] = r["low_above"] / r["low_takers"]                    # survivors only
    r["over_cohort"] = r["low_above"] / r["expected_low_children"]          # over who should have arrived
    r["low_reach"] = r["low_takers"] / r["expected_low_children"]
    r.sort_values("over_cohort", ascending=False).round(4).to_csv(OUT / "resilience.csv", index=False)
    print(r[["among_takers", "over_cohort", "low_reach"]].corr(method="spearman").round(2).to_string())


STEPS = {"arrival": arrival, "context": context, "mother": mother, "father": father, "resilience": resilience}


def main(argv):
    db = connect()
    OUT.mkdir(parents=True, exist_ok=True)
    for step in argv or list(STEPS):
        STEPS[step](db)
    db.close()


if __name__ == "__main__":
    main(sys.argv[1:])
