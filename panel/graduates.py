"""
Who reaches the end of school: enrolment and approval in grade 11 (and its adult equivalent, cycle 6), by
municipality, year and sector.

    python -m panel.graduates

Source: MEN, "Numero de bachilleres por ETC" (datos.gov.co 5c2k-ahfc): per municipality and year, students
enrolled in grade 11 (day school) and in cycle 26 (adult education, the last cycle of the media), and those
who passed, official and non-official.

It is the denominator of participation in Saber 11 (who sat the exam out of who was in grade 11), and cycle
26 is where students who leave the day school finish (the trace of "sending the others later").

Validation (DataQualityFlags, source 'men', table UpperSecondaryEnrolment):
- official plus non-official that differs from the total: inconsistent, loaded as given;
- approved above enrolled: inconsistent, loaded;
- a code that is not a municipality: not loaded, printed.

Loads Education_Outcomes.UpperSecondaryEnrolment.
"""
from pathlib import Path

import pandas as pd

from panel import dane
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "men"


VALUES = ["matricula_11_total", "matricula_26_total", "matricula_11_oficial", "matricula_26_oficial", "matricula_11_no_oficial",
          "matricula_26_no_oficial", "aprobados_11_oficial", "aprobados_26_oficial", "aprobados_11_no_oficial",
          "aprobados_26_no_oficial", "aprobados_11_total", "aprobados_26_total"]


def copies(d):
    """The source repeats whole years under another label: 2022 and 2024 appear twice, once with figures
    identical to another year's (a 2022 block equal to a 2024 block, and 2025 equal to 2024). A row whose
    figures are identical to a row of another year of the same municipality is a copy. Of each set of copies
    only the earliest year is kept, and only if that year has no other row; the rest are not loaded (error)."""
    d = d.drop_duplicates(["municipality_id", "year"] + VALUES).copy()
    d["sig"] = d[VALUES].fillna("").agg("|".join, axis=1)
    years = d.groupby(["municipality_id", "sig"])["year"].transform("nunique")
    copied = years > 1
    own = d[~copied].groupby(["municipality_id", "year"]).size()
    keep = pd.Series(False, index=d.index)
    for (m, sig), g in d[copied].groupby(["municipality_id", "sig"]):
        first = g.sort_values("year").iloc[0]
        if (m, first["year"]) not in own.index:
            keep[first.name] = True
    drop = copied & ~keep
    f = d[drop]
    flags = [pd.DataFrame({"source": "men", "source_table": "UpperSecondaryEnrolment", "column_name": "year",
                           "municipality_id": f["municipality_id"].values, "period": f["year"].astype(str).values, "kind": "error",
                           "value": pd.to_numeric(f["matricula_11_total"], errors="coerce").values,
                           "note": "figures identical to another year of the same municipality (a copied year); not loaded"})]
    d = d[~drop]
    twice = d.duplicated(["municipality_id", "year"], keep=False)
    if twice.any():
        print(f"  {twice.sum():,} rows still twice in a year with different figures: not loaded")
        d = d[~twice]
    print(f"  {drop.sum():,} copied rows not loaded; years kept {sorted(d['year'].unique())}")
    return d.drop(columns="sig"), flags


def main():
    path = CACHE / "graduates.csv"
    if not path.exists():
        from panel.socrata import app_token, query
        CACHE.mkdir(parents=True, exist_ok=True)
        query("5c2k-ahfc", "*", order=":id", token=app_token()).to_csv(path, index=False)
    d = pd.read_csv(path, dtype=str)
    known = set(dane.municipalities()["cod_mpio"])
    d["code"] = dane.normalize_code(d["codigo_municipio"])
    bad = ~d["code"].isin(known)
    print(f"  {len(d):,} rows, {bad.sum():,} outside a municipality ({sorted(d.loc[bad, 'codigo_municipio'].unique())[:6]})")
    d = d[~bad].copy()
    d["municipality_id"], d["year"] = d["code"].astype(int), pd.to_numeric(d["a_o"]).astype(int)
    d, flags = copies(d)
    rows = []
    for grade in ("11", "26"):
        for sector, suffix in (("official", "oficial"), ("private", "no_oficial")):
            rows.append(pd.DataFrame({"municipality_id": d["municipality_id"], "year": d["year"], "grade": grade, "sector": sector,
                                      "enrolled": pd.to_numeric(d[f"matricula_{grade}_{suffix}"], errors="coerce"),
                                      "approved": pd.to_numeric(d[f"aprobados_{grade}_{suffix}"], errors="coerce")}))
        tot = pd.to_numeric(d[f"matricula_{grade}_total"], errors="coerce")
        parts = pd.to_numeric(d[f"matricula_{grade}_oficial"], errors="coerce") + pd.to_numeric(d[f"matricula_{grade}_no_oficial"], errors="coerce")
        off = (tot - parts).abs() > 0
        flags.append(pd.DataFrame({"source": "men", "source_table": "UpperSecondaryEnrolment", "column_name": f"enrolled_{grade}",
                                   "municipality_id": d.loc[off, "municipality_id"].values, "period": d.loc[off, "year"].astype(str).values,
                                   "kind": "inconsistent", "value": tot[off].values, "note": "official plus non-official differs from the total"}))
    e = pd.concat(rows, ignore_index=True)
    e = e.groupby(["municipality_id", "year", "grade", "sector"], as_index=False)[["enrolled", "approved"]].sum(min_count=1)
    over = e["approved"] > e["enrolled"]
    flags.append(pd.DataFrame({"source": "men", "source_table": "UpperSecondaryEnrolment", "column_name": "approved",
                               "municipality_id": e.loc[over, "municipality_id"].values, "period": e.loc[over, "year"].astype(str).values,
                               "kind": "inconsistent", "value": e.loc[over, "approved"].values, "note": "approved above enrolled"}))
    f = pd.concat(flags, ignore_index=True)
    print(f"  {e['year'].min()}-{e['year'].max()}; grade 11 enrolled {e[e.grade == '11'].groupby('year')['enrolled'].sum().round().to_dict()}")
    print(f"  {len(f):,} findings")
    db = connect()
    cur = db.cursor()
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source = 'men' AND source_table = 'UpperSecondaryEnrolment'")
    if len(f):
        load(cur, "RelationsAndConclusions.DataQualityFlags", f,
             ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    cur.execute("TRUNCATE TABLE Education_Outcomes.UpperSecondaryEnrolment")
    load(cur, "Education_Outcomes.UpperSecondaryEnrolment", e, ["municipality_id", "year", "grade", "sector", "enrolled", "approved"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
