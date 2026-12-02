"""
Who arrived, and where they live: the 2018 census microdata (DANE CNPV 2018, catalog 643), person by person,
counted per municipality, area, locality, urban sector and age group (decision 104).

    python -m panel.census_migration [--data /datos/investigacion/Data/Censo2018_microdatos]

Each department's zip holds a CSV zip with the persons (CNPV2018_5PER_A2_<dd>.CSV) and the geographic frame
(CNPV2018_MGN_A2_<dd>.CSV). They join on COD_ENCUESTAS and U_VIVIENDA, which places each dwelling in its urban
sector, section and block, or in the rural part. The zips are read in memory, never extracted.

The census asks where each person lived five years earlier (PA_VIVIA_5ANOS) and twelve months earlier
(PA_VIVIA_1ANO): 1 not yet born, 2 this municipality, 3 another Colombian municipality, 4 another country,
6 not applicable, 9 not informed. It does not ask why the person moved: an arrival from another municipality is
a displaced family, a worker or a student alike; an arrival from another country in 2013-2018 is mostly
Venezuelan. Birthplace (PA_LUG_NAC): 1 this municipality, 2 another, 3 another country.

Loads Structural_Violence.CensusMigration2018: per municipality, area (urban: cabecera; rural: resto),
locality (UA1_LOCALIDAD, the localidad or comuna where DANE codes it), urban sector (U_SECT_URB; '' for rural)
and five-year age group (P_EDADR): persons, arrivals in the last five years from another municipality and from
another country, the same for the last twelve months, persons born abroad, and persons attending school.
"""
import argparse
import io
import re
import zipfile
from pathlib import Path

import pandas as pd

from panel.load_db import connect, load

DATA = Path("/datos/investigacion/Data/Censo2018_microdatos")
PERSON_COLS = ["U_DPTO", "U_MPIO", "UA_CLASE", "COD_ENCUESTAS", "U_VIVIENDA", "P_EDADR",
               "PA_LUG_NAC", "PA_VIVIA_5ANOS", "PA_VIVIA_1ANO", "PA_ASISTENCIA"]
FRAME_COLS = ["COD_ENCUESTAS", "U_VIVIENDA", "UA1_LOCALIDAD", "U_SECT_URB"]
KEY = ["municipality_id", "area", "locality", "urban_sector", "age_group"]
COLUMNS = KEY + ["persons", "moved_5y_municipality", "moved_5y_abroad", "moved_1y_municipality", "moved_1y_abroad",
                 "born_abroad", "attending_school"]


def inner_csv_zip(outer: Path) -> zipfile.ZipFile:
    z = zipfile.ZipFile(outer)
    name = next(n for n in z.namelist() if n.upper().endswith("_CSV.ZIP"))
    return zipfile.ZipFile(io.BytesIO(z.read(name)))


def read(z: zipfile.ZipFile, pattern: str, cols: list) -> pd.DataFrame:
    name = next(n for n in z.namelist() if re.search(pattern, n, re.I))
    with z.open(name) as f:
        return pd.read_csv(f, usecols=cols, dtype=str, encoding="latin-1")


def department(path: Path) -> pd.DataFrame:
    z = inner_csv_zip(path)
    p = read(z, r"_5PER_", PERSON_COLS)
    g = read(z, r"_MGN_", FRAME_COLS).drop_duplicates(["COD_ENCUESTAS", "U_VIVIENDA"])
    p = p.merge(g, on=["COD_ENCUESTAS", "U_VIVIENDA"], how="left")
    unplaced = p["U_SECT_URB"].isna().mean()
    p["municipality_id"] = (p["U_DPTO"].astype(int) * 1000 + p["U_MPIO"].astype(int))
    p["area"] = p["UA_CLASE"].map({"1": "urban"}).fillna("rural")
    p["locality"] = p["UA1_LOCALIDAD"].fillna("").str.strip()
    p["urban_sector"] = p["U_SECT_URB"].fillna("").str.strip().where(p["area"] == "urban", "")
    p["age_group"] = pd.to_numeric(p["P_EDADR"], errors="coerce").fillna(0).astype(int)
    v5, v1 = p["PA_VIVIA_5ANOS"], p["PA_VIVIA_1ANO"]
    p["persons"] = 1
    p["moved_5y_municipality"] = (v5 == "3").astype(int)
    p["moved_5y_abroad"] = (v5 == "4").astype(int)
    p["moved_1y_municipality"] = (v1 == "3").astype(int)
    p["moved_1y_abroad"] = (v1 == "4").astype(int)
    p["born_abroad"] = (p["PA_LUG_NAC"] == "3").astype(int)
    p["attending_school"] = (p["PA_ASISTENCIA"] == "1").astype(int)
    out = p.groupby(KEY, as_index=False)[COLUMNS[len(KEY):]].sum()
    print(f"  {path.name:<45} {len(p):>10,} persons, {len(out):>8,} rows; dwellings without a frame row {unplaced:.2%}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()
    files = sorted(args.data.glob("[0-9][0-9]_*.zip"))
    if len(files) != 33:
        raise SystemExit(f"expected 33 department files in {args.data}, found {len(files)}")
    out = pd.concat([department(f) for f in files], ignore_index=True)
    db = connect()
    cur = db.cursor()
    cur.execute("SELECT id FROM RelationsAndConclusions.Municipalities")
    known = {r[0] for r in cur.fetchall()}
    bad = ~out["municipality_id"].isin(known)
    if bad.any():
        print(f"  {out.loc[bad, 'municipality_id'].nunique()} codes that are not DANE municipalities, "
              f"{int(out.loc[bad, 'persons'].sum()):,} persons, left out: {sorted(out.loc[bad, 'municipality_id'].unique())[:10]}")
    out = out[~bad]
    cur.execute("TRUNCATE TABLE Structural_Violence.CensusMigration2018")
    load(cur, "Structural_Violence.CensusMigration2018", out, COLUMNS)
    db.commit()
    t = out[COLUMNS[len(KEY):]].sum()
    print(f"  persons {t['persons']:,}; moved in 5 years from another municipality {t['moved_5y_municipality']:,}, "
          f"from abroad {t['moved_5y_abroad']:,}; born abroad {t['born_abroad']:,}")


if __name__ == "__main__":
    main()
