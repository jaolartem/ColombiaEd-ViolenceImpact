"""
Population by area: the urban and rural denominators of every municipality, 1995-2042.

    python -m panel.population

DANE's municipal projections (the three files of panel.dane, based on the 2018 census) give, for each
municipality and year, the population of the cabecera municipal (urban) and of the centros poblados y
rural disperso (rural). Rates for the urban and the rural part of a municipality are computed against
these, never against the total (decision 47).

Validation (DataQualityFlags, source 'dane', table PopulationByArea):
- urban plus rural that differs from DANE's total for the municipality by more than one person:
  inconsistent, loaded as DANE gives it;
- a code that is not a municipality: not loaded, printed.

Loads RelationsAndConclusions.PopulationByArea.
"""
from pathlib import Path

import pandas as pd

from panel import dane
from panel.load_db import connect, load

AREAS = {"Cabecera Municipal": "urban", "Centros Poblados y Rural Disperso": "rural", "Total": "total"}


def read(cache_dir: Path = Path("cache/dane")) -> pd.DataFrame:
    dane.load_population(cache_dir)                  # makes sure the files are in the cache
    frames = []
    for name, spec in dane.POPULATION_FILES.items():
        df = pd.read_excel(cache_dir / name, sheet_name=spec.get("sheet", 0), header=spec["header"], dtype={spec["code"]: str})
        frames.append(pd.DataFrame({
            "cod_mpio": dane.normalize_code(df[spec["code"]]),
            "year": pd.to_numeric(df[spec["year"]], errors="coerce"),
            "area": df["ÁREA GEOGRÁFICA"].map(AREAS),
            "population": pd.to_numeric(df[spec["value"]], errors="coerce"),
        }).dropna())
    p = pd.concat(frames, ignore_index=True)
    p["year"] = p["year"].astype(int)
    return p.drop_duplicates(["cod_mpio", "year", "area"], keep="last")      # the newer file wins on overlap


def main():
    p = read()
    known = set(dane.municipalities()["cod_mpio"])
    out = ~p["cod_mpio"].isin(known)
    print(f"  {p.loc[out, 'cod_mpio'].nunique():,} codes that are not municipalities, not loaded: "
          f"{sorted(p.loc[out, 'cod_mpio'].unique())[:8]}")
    p = p[~out].copy()
    p["municipality_id"] = p["cod_mpio"].astype(int)
    w = p.pivot_table(index=["municipality_id", "year"], columns="area", values="population", aggfunc="sum").reset_index()
    off = (w["urban"] + w["rural"] - w["total"]).abs() > 1
    f = w[off]
    flags = pd.DataFrame({"source": "dane", "source_table": "PopulationByArea", "column_name": "population",
                          "municipality_id": f["municipality_id"].values, "period": f["year"].astype(str).values,
                          "kind": "inconsistent", "value": (f["urban"] + f["rural"]).values,
                          "note": ("urban plus rural; DANE's total is " + f["total"].astype(int).astype(str)).values})
    print(f"  urban plus rural differs from the total in {len(flags):,} municipality-years")
    a = p[p["area"].isin(["urban", "rural"])][["municipality_id", "year", "area", "population"]]
    a["population"] = a["population"].round().astype(int)
    db = connect()
    cur = db.cursor()
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source = 'dane' AND source_table = 'PopulationByArea'")
    if len(flags):
        load(cur, "RelationsAndConclusions.DataQualityFlags", flags,
             ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    cur.execute("TRUNCATE TABLE RelationsAndConclusions.PopulationByArea")
    load(cur, "RelationsAndConclusions.PopulationByArea", a, ["municipality_id", "year", "area", "population"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
