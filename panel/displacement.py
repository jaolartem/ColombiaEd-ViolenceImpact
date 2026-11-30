"""
Forced displacement read with its caveats (decision 56): the victims registry is not a clean record, so it is read
for trend and composition and set beside events that are hard to hide.

- Structural_Violence.DisplacementRegistry: RUV (UARIV, krnc-8azs), latest cut only: people displaced by municipality
  of expulsion (occurrence) and of arrival, year and life stage. Registration lags the facts and some people are
  under-registered or registered without being victims; never read alone.
- Structural_Violence.MassDisplacementEvents: OCHA Colombia mass displacement events (50 people or 10 families or
  more; HDX "Colombia: Desplazamientos", cut 2026-10-05), by municipality and month.
- RelationsAndConclusions.DisplacementAgreement: per municipality and year, the RUV expulsion rate per 100,000
  against the municipality's own robust trend, OCHA mass events, CNMH events with forced displacement as a
  simultaneous act, and Fiscalia proceedings for forced displacement (art. 180); a municipality-year where two
  sources or more agree is a displacement event of high confidence.

Defensoria early warnings (SAT) are not published as open data; that is a gap.

Run:  python -m panel.displacement
"""
import numpy as np
import pandas as pd

from panel.load_db import connect, load
from panel.socrata import app_token, query

OCHA = "cache/ocha/ocha_current.xlsx"


def registry(token) -> pd.DataFrame:
    # the latest cut, from the much smaller national report; the cut is text, day first ("31/10/2026"), so it is
    # ordered as a date, not as text
    cuts = query("e29y-pi4y", "fecha_corte, count(*) as n", group="fecha_corte", token=token)
    latest = cuts.assign(d=pd.to_datetime(cuts["fecha_corte"], dayfirst=True, format="mixed", errors="coerce")).sort_values("d")["fecha_corte"].iloc[-1]
    # the municipal report has 24.7 million rows: aggregated one department at a time, or the server times out
    depts = query("krnc-8azs", "cod_estado_depto, count(*) as n", where=f"fecha_corte = '{latest}'",
                  group="cod_estado_depto", token=token)["cod_estado_depto"].dropna().tolist()
    frames = []
    for dep in depts:
        frames.append(query("krnc-8azs", "cod_ciudad_muni, vigencia, ciclo_vital, sum(per_ocu::number) as expelled, "
                                         "sum(per_llegada::number) as arrived, sum(eventos::number) as events",
                            where=f"fecha_corte = '{latest}' AND cod_estado_depto = '{dep}' AND upper(hecho) like '%DESPLAZAMIENTO%'",
                            group="cod_ciudad_muni, vigencia, ciclo_vital", token=token))
    r = pd.concat(frames, ignore_index=True)
    r["municipality_id"] = pd.to_numeric(r["cod_ciudad_muni"], errors="coerce")
    r["year"] = pd.to_numeric(r["vigencia"], errors="coerce")
    for c in ("expelled", "arrived", "events"):
        r[c] = pd.to_numeric(r[c], errors="coerce").fillna(0).astype(int)
    r["life_stage"] = r["ciclo_vital"].astype(str).str.strip().str.slice(0, 60)
    r = r.dropna(subset=["municipality_id", "year"])
    r = r[(r["year"] >= 1985) & (r["year"] <= 2026)]
    r["municipality_id"] = r["municipality_id"].astype(int)
    r["year"] = r["year"].astype(int)
    r["cut"] = pd.to_datetime(latest, dayfirst=True, format="mixed").date()
    print(f"  RUV cut {str(latest)[:10]}: {len(r):,} rows; expelled {r['expelled'].sum():,}, arrived {r['arrived'].sum():,}")
    return r[["municipality_id", "year", "life_stage", "expelled", "arrived", "events", "cut"]]


def mass_events() -> pd.DataFrame:
    o = pd.read_excel(OCHA)
    o.columns = [str(c) for c in o.columns]
    year_col = next(c for c in o.columns if c.startswith("A") and len(c) <= 4)
    m = pd.DataFrame({
        "municipality_id": pd.to_numeric(o["Divipola Municipal"], errors="coerce"),
        "year": pd.to_numeric(o[year_col], errors="coerce"),
        "month": pd.to_numeric(o["Mes"], errors="coerce"),
        "people": pd.to_numeric(o["Victimas"], errors="coerce"),
        "minors": pd.to_numeric(o[[c for c in o.columns if "Menor de 18" in c][0]], errors="coerce"),
        "events": pd.to_numeric(o["Eventos"], errors="coerce"),
    }).dropna(subset=["municipality_id", "year"])
    m = m.astype({"municipality_id": int, "year": int}).reset_index(drop=True)
    m["id"] = m.index + 1
    print(f"  OCHA mass displacement: {len(m):,} municipality-months, {int(m['events'].sum()):,} events, "
          f"{int(m['people'].sum()):,} people, {m['year'].min()}-{m['year'].max()}")
    return m


def agreement(ruv: pd.DataFrame, ocha: pd.DataFrame) -> pd.DataFrame:
    db = connect()
    pop = pd.read_sql("SELECT municipality_id, year, population FROM RelationsAndConclusions.Population", db)
    cnmh = pd.read_sql("SELECT e.municipality_id, YEAR(e.day) year, COUNT(DISTINCT e.id) n, SUM(a.persons) persons "
                       "FROM Physical_Violence.ViolenceEvents e JOIN Physical_Violence.EventSimultaneousActs a ON a.event_id = e.id "
                       "JOIN Physical_Violence.SimultaneousActs s ON s.id = a.act_id "
                       "WHERE s.code = 'forced_displacement' AND e.municipality_id IS NOT NULL AND e.day IS NOT NULL "
                       "GROUP BY e.municipality_id, YEAR(e.day)", db)
    fis = pd.read_sql("SELECT p.municipality_id, p.year, SUM(p.processes) n FROM RelationsAndConclusions.CriminalProceedings p "
                      "JOIN RelationsAndConclusions.Crimes c ON c.id = p.crime_id WHERE c.article = 180 "
                      "GROUP BY p.municipality_id, p.year", db)
    db.close()
    pop["year"] = pop["year"].astype(int)
    a = ruv.groupby(["municipality_id", "year"], as_index=False)["expelled"].sum()
    a = a.merge(pop, on=["municipality_id", "year"], how="left")
    a["ruv_rate"] = a["expelled"] / a["population"] * 1e5
    # each municipality against its own history: robust z of the rate (median and MAD of its other years)
    def robust(g):
        x = g["ruv_rate"]
        med = x.median()
        mad = (x - med).abs().median() * 1.4826
        return (x - med) / (mad if mad > 0 else np.nan)
    a["ruv_z"] = a.groupby("municipality_id", group_keys=False).apply(robust)
    o = ocha.groupby(["municipality_id", "year"], as_index=False).agg(ocha_events=("events", "sum"), ocha_people=("people", "sum"))
    a = (a.merge(o, on=["municipality_id", "year"], how="outer")
          .merge(cnmh.rename(columns={"n": "cnmh_events", "persons": "cnmh_persons"}), on=["municipality_id", "year"], how="outer")
          .merge(fis.rename(columns={"n": "fiscalia_180"}), on=["municipality_id", "year"], how="outer"))
    for c in ("expelled", "ocha_events", "ocha_people", "cnmh_events", "cnmh_persons", "fiscalia_180"):
        a[c] = a[c].fillna(0).astype(int)
    # a source "says displacement" when: the RUV rate is far above the municipality's own trend (z >= 3) and at least
    # 100 people per 100,000; OCHA records a mass event; the CNMH records an event with forced displacement; the
    # Fiscalia opens 5 or more art. 180 proceedings
    a["ruv_signal"] = ((a["ruv_z"] >= 3) & (a["ruv_rate"] >= 100)).astype(int)
    a["ocha_signal"] = (a["ocha_events"] > 0).astype(int)
    a["cnmh_signal"] = (a["cnmh_events"] > 0).astype(int)
    a["fiscalia_signal"] = (a["fiscalia_180"] >= 5).astype(int)
    a["sources"] = a[["ruv_signal", "ocha_signal", "cnmh_signal", "fiscalia_signal"]].sum(axis=1)
    a["confidence"] = np.select([a["sources"] >= 2, a["sources"] == 1], ["high", "single"], "none")
    a = a[(a["year"] >= 1985) & (a["year"] <= 2026)]
    print(f"  agreement: {len(a):,} municipality-years; high confidence: {(a['confidence'] == 'high').sum():,}; "
          f"single source: {(a['confidence'] == 'single').sum():,}")
    return a


def main():
    token = app_token()
    ruv = registry(token)
    ocha = mass_events()
    a = agreement(ruv, ocha)
    db = connect()
    cur = db.cursor()
    for t in ("Structural_Violence.DisplacementRegistry", "Structural_Violence.MassDisplacementEvents",
              "RelationsAndConclusions.DisplacementAgreement"):
        cur.execute(f"TRUNCATE TABLE {t}")
    load(cur, "Structural_Violence.DisplacementRegistry", ruv,
         ["municipality_id", "year", "life_stage", "expelled", "arrived", "events", "cut"])
    load(cur, "Structural_Violence.MassDisplacementEvents", ocha,
         ["id", "municipality_id", "year", "month", "people", "minors", "events"])
    load(cur, "RelationsAndConclusions.DisplacementAgreement", a,
         ["municipality_id", "year", "expelled", "ruv_rate", "ruv_z", "ocha_events", "ocha_people", "cnmh_events",
          "cnmh_persons", "fiscalia_180", "ruv_signal", "ocha_signal", "cnmh_signal", "fiscalia_signal", "sources",
          "confidence"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
