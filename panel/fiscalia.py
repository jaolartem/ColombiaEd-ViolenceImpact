"""
Criminal proceedings of the Fiscalia General de la Nacion, by municipality, year and crime.

    python -m panel.fiscalia            # download (cached per year), validate and load

Source: Fiscalia, "Procesos Fiscalia - V3" (datos.gov.co dbdv-iihs), one row per criminal proceeding
(noticia criminal) of the SPOA system, anonymised. Counted here by the municipality and year of the
facts, the crime (its code in the Penal Code: law 599 of 2000 and later), whether the facts happened
in an urban or rural place, and the grade the Fiscalia records: consummated, aggravated, attempted or both. A proceeding is a reported crime, not a proven one: the series says what
reached the Fiscalia, which depends on reporting as much as on the facts.

One measure covers violence (homicide, threats, forced displacement, recruitment of minors, sexual
crimes) and corruption (crimes against the public administration: embezzlement, bribery, extortion by
officials, contracts without legal requirements, prevaricate), which is why it is read whole
(decision 40).

Coverage: the accusatory system (law 906 of 2004) entered judicial districts one after another from
2005 to 2008. National counts go from 1,308 proceedings with facts in 2004 to 187,507 in 2009 and
1,050,454 in 2010; the series is comparable from 2010. The latest year is open until the cut-off.

Validation before loading (DataQualityFlags, source 'fiscalia'):
- a DANE code that is not a municipality, or no year of the facts: not loaded, counted and printed;
- the Penal Code title written two ways ("Administracion De Publica", "Administracion Publica"): one;
- a crime code under more than one name: the most frequent name is kept;
- each crime carries the article that defines it (the first "Art. N" of its name): homicide is one article
  and twenty codes, one per aggravation;
- the total of a municipality jumps more than threefold, or falls below a third, from one year to the
  next from 2011 on (with at least 100 proceedings on one side): break, annotated.

Reading homicide: attempts are 19% of homicide proceedings (2010-2025). Consummated homicide
proceedings 2015-2024 are 259,096 against 125,186 deaths in Medicina Legal: one death can open more than
one proceeding (a proceeding split by ruptura, or connected ones), so the count is of proceedings, not of
victims, and its level is read against Medicina Legal and the Police, its movement on its own.

Loads RelationsAndConclusions.PenalCodeTitles, PenalCodeChapters, Crimes and CriminalProceedings.
"""
import re
from pathlib import Path

import pandas as pd

from panel import dane
from panel.load_db import connect, load
from panel.socrata import app_token, query

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "fiscalia"
GRADES = {"Ninguno": "none", "Agravado": "aggravated", "Tentativa": "attempt", "Tentativa/Agravado": "attempt_aggravated"}
DATASET = "dbdv-iihs"
AREAS = {"URBANA": "urban", "URBANO": "urban", "RURAL": "rural"}


def download():
    CACHE.mkdir(parents=True, exist_ok=True)
    token = app_token()
    years = query(DATASET, "a_o_hecho, count(*) as n", group="a_o_hecho", token=token)
    frames = []
    for y in sorted(years["a_o_hecho"].dropna()):
        path = CACHE / f"proceedings_grade_{re.sub(r'[^0-9A-Za-z]', '_', y)}.csv"
        if not path.exists():
            select = "cod_dane_hecho, deli_id, dir_hecho_rural_urbana, grado_delito, count(*) as n"
            group = "cod_dane_hecho, deli_id, dir_hecho_rural_urbana, grado_delito"
            try:
                df = query(DATASET, select, where=f"a_o_hecho = '{y}'", group=group, token=token, retries=2)
            except Exception:                     # a year too heavy for one request is asked month by month
                parts = [query(DATASET, select, where=f"a_o_hecho = '{y}' AND mes_hecho = '{m}'", group=group,
                               token=token, retries=4)
                         for m in query(DATASET, "mes_hecho, count(*) as n", where=f"a_o_hecho = '{y}'",
                                        group="mes_hecho", token=token)["mes_hecho"]]
                df = pd.concat(parts, ignore_index=True)
                df["n"] = pd.to_numeric(df["n"])
                df = df.groupby([c.strip() for c in group.split(",")], as_index=False, dropna=False)["n"].sum()
            df.to_csv(path, index=False)
        df = pd.read_csv(path, dtype=str)
        print(f"  {y}: {pd.to_numeric(df['n']).sum():>10,.0f} proceedings, {len(df):>8,} groups", flush=True)
        frames.append(df.assign(year=y))
    crimes = CACHE / "crimes.csv"
    if not crimes.exists():
        query(DATASET, "deli_id, delito, capitulo_delito, titulo_delito, count(*) as n",
              group="deli_id, delito, capitulo_delito, titulo_delito", token=token).to_csv(crimes, index=False)
    return pd.concat(frames, ignore_index=True), pd.read_csv(crimes, dtype=str)


def catalog(c: pd.DataFrame):
    """The Penal Code as the source writes it: title > chapter > crime, each crime under its code."""
    c = c.dropna(subset=["deli_id"]).copy()
    c["n"] = pd.to_numeric(c["n"])
    c["titulo_delito"] = c["titulo_delito"].str.strip().str.replace("Administracion De Publica", "Administracion Publica")
    for col in ("delito", "capitulo_delito", "titulo_delito"):
        c[col] = c[col].fillna("Sin informacion").str.strip().str.slice(0, 255)
    c = c.sort_values("n", ascending=False).drop_duplicates("deli_id")       # one name per code: the most used
    titles = pd.DataFrame({"name": sorted(c["titulo_delito"].unique())})
    titles["id"] = range(1, len(titles) + 1)
    c["title_id"] = c["titulo_delito"].map(dict(zip(titles["name"], titles["id"])))
    chapters = c[["title_id", "capitulo_delito"]].drop_duplicates().rename(columns={"capitulo_delito": "name"})
    chapters = chapters.sort_values(["title_id", "name"]).reset_index(drop=True)
    chapters["id"] = range(1, len(chapters) + 1)
    c = c.merge(chapters.rename(columns={"name": "capitulo_delito", "id": "chapter_id"}), on=["title_id", "capitulo_delito"])
    crimes = c[["deli_id", "delito", "chapter_id"]].set_axis(["id", "name", "chapter_id"], axis=1)
    crimes["id"] = pd.to_numeric(crimes["id"]).astype(int)
    # the article of the Penal Code that defines it: the first "Art. N" of the name (the rest are aggravations)
    crimes["article"] = pd.to_numeric(crimes["name"].str.extract(r"Art\.\s*(\d+)", expand=False), errors="coerce").astype("Int64")
    return titles, chapters, crimes


def main():
    p, c = download()
    titles, chapters, crimes = catalog(c)
    known = set(dane.municipalities()["cod_mpio"])
    p["n"] = pd.to_numeric(p["n"])
    p["cod_mpio"] = dane.normalize_code(p["cod_dane_hecho"])
    p["year_n"] = pd.to_numeric(p["year"], errors="coerce")
    p["crime_id"] = pd.to_numeric(p["deli_id"], errors="coerce")
    no_year = p["year_n"].isna()
    out = ~p["cod_mpio"].isin(known)
    no_crime = ~p["crime_id"].isin(set(crimes["id"]))
    print(f"  not loaded: {p.loc[no_year, 'n'].sum():,.0f} without year of the facts, "
          f"{p.loc[out & ~no_year, 'n'].sum():,.0f} whose place is not a municipality "
          f"(codes {sorted(p.loc[out & ~no_year, 'cod_dane_hecho'].fillna('none').unique())[:8]}), "
          f"{p.loc[no_crime & ~out & ~no_year, 'n'].sum():,.0f} without a crime code")
    p = p[~no_year & ~out & ~no_crime].copy()
    p["municipality_id"] = p["cod_mpio"].astype(int)
    p["year"] = p["year_n"].astype(int)
    p["crime_id"] = p["crime_id"].astype(int)
    p["area"] = p["dir_hecho_rural_urbana"].str.strip().str.upper().map(AREAS).fillna("unknown")
    p["grade"] = p["grado_delito"].str.strip().map(GRADES).fillna("unknown")
    p = p.groupby(["municipality_id", "year", "crime_id", "area", "grade"], as_index=False)["n"].sum().rename(columns={"n": "processes"})

    tot = p.groupby(["municipality_id", "year"], as_index=False)["processes"].sum().sort_values(["municipality_id", "year"])
    prev = tot.groupby("municipality_id")["processes"].shift()
    gap = tot["year"] - tot.groupby("municipality_id")["year"].shift()
    e, b = tot["processes"].astype(float), prev.astype(float)
    jump = (tot["year"] >= 2011) & (gap == 1) & (pd.concat([e, b], axis=1).max(axis=1) >= 100) & ((e > 3 * b) | (e < b / 3))
    f = tot[jump.fillna(False)]
    flags = pd.DataFrame({"source": "fiscalia", "source_table": "CriminalProceedings", "column_name": "processes",
                          "municipality_id": f["municipality_id"].values, "period": f["year"].astype(str).values,
                          "kind": "break", "value": f["processes"].values,
                          "note": ("proceedings " + b[jump.fillna(False)].astype(int).astype(str) + " the year before").values})
    print(f"  Fiscalia break {len(flags):>8,}")

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source = 'fiscalia'")
    if len(flags):
        load(cur, "RelationsAndConclusions.DataQualityFlags", flags,
             ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    for t in ("CriminalProceedings", "Crimes", "PenalCodeChapters", "PenalCodeTitles"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.PenalCodeTitles", titles, ["id", "name"])
    load(cur, "RelationsAndConclusions.PenalCodeChapters", chapters, ["id", "title_id", "name"])
    load(cur, "RelationsAndConclusions.Crimes", crimes, ["id", "name", "article", "chapter_id"])
    load(cur, "RelationsAndConclusions.CriminalProceedings", p, ["municipality_id", "year", "crime_id", "area", "grade", "processes"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
