"""Which municipalities lost population, and was it violence or the economy?

  python -m panel.population_loss

Population: DANE back-projections on the 2018 census base (RelationsAndConclusions.Population), summed over constant
territories (a municipality that was later split counts with its offspring). Only the census-anchored intervals are
used: 1995-2005 (1995 sits next to the 1993 census) and 2005-2018. After 2018 the series is a projection, not an
observation.

Violence, per interval and territory, over the population at the start:
  - expelled: persons registered as forcibly displaced from the municipality (RUV, StructuralViolence.DisplacementRegistry);
  - victims: CNMH conflict victims (selective killings, massacres, forced disappearance, kidnapping, combat, landmines,
    recruitment, sexual violence; PhysicalViolence.ViolenceEvents).

Who left (age signature), from the 5-year age groups of PopulationBySexAge, over 10 years (1995-2005 and 2008-2018):
each cohort's size at the end over its size at the start, divided by the same ratio for the whole country (which
takes out mortality). Families fleeing take children with them; people leaving for work are mostly young adults.
  - children: aged 0-9 at the start;
  - young: aged 15-24 at the start;
  - adults: aged 30-49 at the start.

Net migration: the same cohorts, all ages 0-69 at the start, summed: end minus what national survival would leave, over
the start population. Births during the interval are left out, so a high-fertility municipality that loses people
does not hide the loss behind its newborns.

Classes, for each territory and interval:
  - grew: population did not fall;
      - hidden loss: it grew, but net migration is -10% or worse and at least 10% of the start population was
        registered as expelled (births covered the flight);
  - violence: population fell and the registered expulsions are 10% or more of the start population;
  - economy: population fell with expulsions under 3% and conflict victims under 2 per 1,000;
  - mixed: population fell, between the two.
Against the expected population (births left out), every territory with net migration of -10% or worse, fallen
or not, gets the same cause rule; persons_gone = -net_migration x start population, a floor (children born and
taken away during the interval are not counted).
National trend: net migration is relative to the country's own cohort retention (deaths and emigration abroad
out). The general exit from the countryside is taken out with a baseline: what calm territories of the same
department and rurality lost (baseline()); beyond_baseline counts only what exceeds it.
Thresholds are fixed here, before looking at which municipalities fall where; sensitivity with 5%/15% in summary.txt.

Outputs: output/population_loss/territories.csv, summary.txt.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from panel.saber11_survivors import connect

OUT = Path("output/population_loss")
INTERVALS = {"1995-2005": (1995, 2005, 1995, 2005), "2005-2018": (2005, 2018, 2008, 2018)}
CNMH = ("AS", "MA", "DF", "SE", "AB", "MI", "RU", "VS")
GROUPS = {"children": (0, 9), "young": (15, 24), "adults": (30, 49), "all": (0, 65)}


def q(db, sql):
    c = db.cursor()
    c.execute(sql)
    d = pd.DataFrame(c.fetchall(), columns=[d[0] for d in c.description])
    for k in ("population", "expelled", "victims"):
        if k in d:
            d[k] = d[k].astype(float)
    return d


def load(db):
    members = q(db, "SELECT m.municipality_id muni, m.territory_id territory, t.name "
                    "FROM relationsandconclusions.constantterritorymembers m "
                    "JOIN relationsandconclusions.constantterritories t ON t.id = m.territory_id")
    pop = q(db, "SELECT municipality_id muni, year, population FROM relationsandconclusions.population "
                "WHERE year IN (1995, 2005, 2008, 2018)")
    ages = q(db, "SELECT municipality_id muni, year, age_from, age_to, SUM(population) population "
                 "FROM relationsandconclusions.populationbysexage WHERE year IN (1995, 2005, 2008, 2018) "
                 "GROUP BY 1, 2, 3, 4")
    disp = q(db, "SELECT municipality_id muni, year, SUM(expelled) expelled FROM structural_violence.displacementregistry "
                 "WHERE cut = (SELECT MAX(cut) FROM structural_violence.displacementregistry) GROUP BY 1, 2")
    vic = q(db, "SELECT municipality_id muni, YEAR(day) year, SUM(victims) victims FROM physical_violence.violenceevents "
                f"WHERE modality_code IN {CNMH} GROUP BY 1, 2")
    area = q(db, "SELECT municipality_id muni, year, area, population FROM relationsandconclusions.populationbyarea "
                 "WHERE year IN (1995, 2005, 2018)")
    names = q(db, "SELECT m.id muni, m.name municipality, d.name department FROM relationsandconclusions.municipalities m "
                  "JOIN relationsandconclusions.departments d ON d.id = m.department_id")
    return members, pop, ages, disp, vic, area, names


def cohort(ages, members, y0, y1):
    """Relative cohort retention per territory: (cohort at y1 / cohort at y0) / the same for the country."""
    a = ages.merge(members[["muni", "territory"]], on="muni")
    five = a[a["age_to"] - a["age_from"] == 4]                      # 5-year groups only (0-4 ... 75-79)
    out = {}
    for g, (lo, hi) in GROUPS.items():
        start = five[(five["year"] == y0) & five["age_from"].between(lo, hi)]
        end = five[(five["year"] == y1) & five["age_from"].between(lo + (y1 - y0), hi + (y1 - y0))]
        s = start.groupby("territory")["population"].sum()
        e = end.groupby("territory")["population"].sum()
        out[g] = (e / s) / (e.sum() / s.sum())
        if g == "all":
            # net migration of everyone alive at the start: end cohort minus what national survival would leave
            out["net_migration"] = (e - s * e.sum() / s.sum()) / s
    return pd.DataFrame(out)


def baseline(t):
    """Net migration a territory would have had without violence: the median of calm territories (expelled < 3%,
    victims < 2 per 1,000) of the same department and rural-share quintile (at least 5 of them), else of the same
    quintile in the whole country. It takes out the general exit from the countryside."""
    parts = []
    for _, g in t.groupby("interval"):
        g = g.copy()
        g["rural_quintile"] = pd.qcut(g["rural_share"], 5, labels=False)
        calm = g[(g["expelled_rate"] < 0.03) & (g["victims_rate"] < 0.002)]
        dep = calm.groupby(["department", "rural_quintile"])["net_migration"].agg(["median", "size"])
        nat = calm.groupby("rural_quintile")["net_migration"].median()
        m = dep.reindex(list(zip(g["department"], g["rural_quintile"])))
        g["baseline"] = np.where((m["size"] >= 5).to_numpy(), m["median"].to_numpy(), g["rural_quintile"].map(nat))
        parts.append(g)
    t = pd.concat(parts)
    t["excess_migration"] = t["net_migration"] - t["baseline"]
    return t


def classify(t, high=0.10, low=0.03, victims=0.002):
    fell = t["change"] < 0
    c = np.select([fell & (t["expelled_rate"] >= high),
                   fell & (t["expelled_rate"] < low) & (t["victims_rate"] < victims),
                   fell,
                   (t["net_migration"] <= -0.10) & (t["expelled_rate"] >= high)],
                  ["violence", "economy", "mixed", "hidden loss"], "grew")
    return pd.Series(c, index=t.index)


def summarise(t):
    lines = []
    t["lost"] = (t["pop_start"] - t["pop_end"]).clip(lower=0)
    cols = ["change", "net_migration", "expelled_rate", "victims_rate", "rural_change", "children", "young", "adults",
            "young_minus_children", "rural_share"]
    for iv, g in t.groupby("interval"):
        lines.append(f"== {iv}")
        agg = g.groupby("class").agg(n=("change", "size"), persons_lost=("lost", "sum"), **{c: (c, "median") for c in cols})
        lines.append(agg.round(3).to_string())
        for c in ("violence", "economy", "hidden loss"):
            lines.append(f"  {c}: " + str(g[g["class"] == c]["department"].value_counts().head(10).to_dict()))
        # against the expected population: every territory whose net migration is -10% or worse, fallen or not
        e = g[g["net_migration"] <= -0.10].copy()
        e["cause"] = np.select([e["expelled_rate"] >= 0.10, (e["expelled_rate"] < 0.03) & (e["victims_rate"] < 0.002)],
                               ["violence", "economy"], "mixed")
        e["total"] = np.where(e["change"] < 0, "fell", "grew")
        e["persons_gone"] = -e["net_migration"] * e["pop_start"]
        e["beyond_baseline"] = (-e["excess_migration"] * e["pop_start"]).clip(lower=0)
        lines.append(f"  net migration -10% or worse: {len(e)} of {len(g)} territories")
        lines.append(e.pivot_table(index="cause", columns="total", values="persons_gone",
                                   aggfunc=["size", "sum"]).round(0).to_string())
        lines.append("  persons gone and beyond the calm baseline:\n"
                     + e.groupby("cause")[["persons_gone", "beyond_baseline"]].sum().round(-3).to_string())
        lines.append("  baseline median: " + f"{g['baseline'].median():.3f}")
        for hi, lo in ((0.05, 0.02), (0.15, 0.05)):
            alt = classify(g, hi, lo).value_counts().to_dict()
            lines.append(f"  sensitivity high {hi:.0%} low {lo:.0%}: {alt}")
    return "\n".join(lines)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    db = connect()
    members, pop, ages, disp, vic, area, names = load(db)
    db.close()
    pop = pop.merge(members[["muni", "territory"]], on="muni")
    P = pop.pivot_table(index="territory", columns="year", values="population", aggfunc="sum")
    rural = (area.merge(members[["muni", "territory"]], on="muni").pivot_table(
        index=["territory", "year"], columns="area", values="population", aggfunc="sum"))
    rural_pop = rural["rural"].unstack()
    rural = (rural["rural"] / rural.sum(axis=1)).unstack()
    # a territory is named after its oldest municipality
    head = members.sort_values("muni").groupby("territory").first()["muni"]
    label = names.set_index("muni").reindex(head.values)
    label.index = head.index
    rows = []
    for name, (y0, y1, a0, a1) in INTERVALS.items():
        d = pd.DataFrame({"pop_start": P[y0], "pop_end": P[y1]})
        d = d[d["pop_start"] > 0]                       # one territory has no population before its creation
        d["change"] = d["pop_end"] / d["pop_start"] - 1
        for src, col in ((disp, "expelled"), (vic, "victims")):
            s = src[(src["year"] > y0) & (src["year"] <= y1)].merge(members[["muni", "territory"]], on="muni")
            d[col] = s.groupby("territory")[col].sum().reindex(d.index).fillna(0)
            d[f"{col}_rate"] = d[col] / d["pop_start"]
        d["rural_share"] = rural[y0]
        d["rural_change"] = rural_pop[y1] / rural_pop[y0] - 1
        d = d.join(cohort(ages, members, a0, a1))
        d["young_minus_children"] = d["young"] - d["children"]
        d["interval"] = name
        rows.append(d.join(label))
    t = pd.concat(rows).reset_index()
    nat = t.groupby("interval")[["pop_start", "pop_end"]].sum()
    t["country_change"] = t["interval"].map(nat["pop_end"] / nat["pop_start"] - 1)
    t = baseline(t.dropna(subset=["rural_share"]))
    t["class"] = classify(t)
    text = summarise(t)
    (OUT / "summary.txt").write_text(text + "\n", encoding="utf-8")
    t.round(4).to_csv(OUT / "territories.csv", index=False)
    print(text)


if __name__ == "__main__":
    main()
