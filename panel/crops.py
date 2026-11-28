"""
What each municipality grows: every crop of the agricultural survey, and coca.

    python -m panel.crops          # download (cached in cache/crops), validate and load

Sources (datos.gov.co):
- Evaluaciones Agropecuarias Municipales (EVA), MinAgricultura, 2007-2018 (2pnw-mmge) and UPRA,
  2019-2025 (uejq-wxrr): area planted and harvested (ha) and production (t) per municipality, crop and
  period. Transitory crops are reported by semester (A, B); permanent crops by year.
- Coca cultivation detected by satellite on 31 December of each year, SIMCI (UNODC and MinJusticia),
  2001-2024 (acs4-3wgp): hectares per municipality. A blank is a year with no coca detected.

Every crop is loaded, not only oil palm and sugar cane (decision 41): a monoculture is a share of what a
municipality grows, and the share needs the whole. The two EVA series name crops differently
(CANA AZUCARERA, "Cana de azucar"): crops are matched on their name without accents or case, and the
renames listed in RENAMES are made one. A crop whose name exists in only one series is kept and is not
continuous across 2018-2019.

Validation before loading (DataQualityFlags, source 'minagricultura' and 'simci'):
- a municipality code outside Municipalities, or a negative value: error, not loaded;
- area harvested above area planted (by more than 1%): inconsistent, loaded;
- planted area of oil palm or sugar cane that jumps more than threefold, or falls below a third, from one
  year to the next (with at least 500 ha on one side): break, annotated.

Loads Territorial_Context.Crops, CropAreas and CocaCultivation.
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

from panel import dane
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "crops"
EVA = {"2007-2018": "2pnw-mmge", "2019-2025": "uejq-wxrr"}
COCA = "acs4-3wgp"
# old name -> new name, both without accents and in capitals
RENAMES = {"CANA AZUCARERA": "CANA DE AZUCAR", "CALABACIN": "CALABACIN, CALABAZA", "CALABAZA": "CALABACIN, CALABAZA"}
WATCHED = ("PALMA DE ACEITE", "CANA DE AZUCAR")


def plain(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().strip()
    return re.sub(r"\s+", " ", s)


def download():
    from panel.socrata import app_token, query
    CACHE.mkdir(parents=True, exist_ok=True)
    files = {"eva_2007_2018.csv": EVA["2007-2018"], "eva_2019_2025.csv": EVA["2019-2025"], "coca.csv": COCA}
    for name, ds in files.items():
        if not (CACHE / name).exists():
            query(ds, "*", order=":id", token=app_token()).to_csv(CACHE / name, index=False)
    return [pd.read_csv(CACHE / n, dtype=str) for n in files]


def eva(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    o = pd.DataFrame({"code": old["c_d_mun"], "period": old["periodo"], "crop": old["desagregaci_n_regional_y"],
                      "group": old["grupo_de_cultivo"], "cycle": old["ciclo_de_cultivo"],
                      "planted": old["rea_sembrada_ha"], "harvested": old["rea_cosechada_ha"],
                      "production": old["producci_n_t"], "series": "eva_2007_2018"})
    n = pd.DataFrame({"code": new["c_digo_dane_municipio"], "period": new["periodo"], "crop": new["desagregaci_n_cultivo"],
                      "group": new["grupo_cultivo"], "cycle": new["ciclo_del_cultivo"],
                      "planted": new["rea_sembrada"], "harvested": new["rea_cosechada"],
                      "production": new["producci_n"], "series": "eva_2019_2025"})
    d = pd.concat([o, n], ignore_index=True)
    d["crop"] = d["crop"].map(plain).replace(RENAMES)
    d["group"], d["cycle"] = d["group"].map(plain), d["cycle"].map(plain)
    d["year"] = pd.to_numeric(d["period"].str[:4], errors="coerce").astype("Int64")
    d["semester"] = d["period"].str[4:].str.strip().replace({"": "Y"}).fillna("Y")
    for c in ("planted", "harvested", "production"):
        d[c] = pd.to_numeric(d[c].astype(str).str.replace(",", "."), errors="coerce")
    d["code"] = dane.normalize_code(d["code"])
    return d


def flag(rows, source, table, column, kind, value, note):
    return pd.DataFrame({"source": source, "source_table": table, "column_name": column,
                         "municipality_id": rows["municipality_id"].values, "period": rows["year"].astype(str).values,
                         "kind": kind, "value": value, "note": note})


def main():
    old, new, coca = download()
    known = set(dane.municipalities()["cod_mpio"])
    d = eva(old, new)
    flags = []
    out = ~d["code"].isin(known) | d["year"].isna()
    print(f"  EVA: {len(d):,} rows; {out.sum():,} with a code that is not a municipality or no year, not loaded "
          f"({sorted(d.loc[out, 'code'].dropna().unique())[:8]})")
    d = d[~out].copy()
    d["municipality_id"] = d["code"].astype(int)
    neg = (d[["planted", "harvested", "production"]] < 0).any(axis=1)
    if neg.any():
        flags.append(flag(d[neg], "minagricultura", "CropAreas", "planted", "error", d.loc[neg, "planted"].values,
                          "negative area or production; not loaded"))
    d = d[~neg]
    key = ["municipality_id", "year", "semester", "crop"]
    twice = d.duplicated(key, keep=False)
    print(f"  {twice.sum():,} rows repeated for the same municipality, period and crop: summed")
    crops = d.sort_values("series").drop_duplicates("crop", keep="last")[["crop", "group", "cycle"]].sort_values("crop")
    crops = crops.rename(columns={"crop": "name", "group": "crop_group"}).reset_index(drop=True)
    crops["id"] = range(1, len(crops) + 1)
    d = d.groupby(key + ["series"], as_index=False)[["planted", "harvested", "production"]].sum(min_count=1)
    d["crop_id"] = d["crop"].map(dict(zip(crops["name"], crops["id"])))
    over = d["harvested"] > d["planted"] * 1.01
    flags.append(flag(d[over], "minagricultura", "CropAreas", "harvested", "inconsistent", d.loc[over, "harvested"].values,
                      "harvested above planted (" + d.loc[over, "planted"].round(1).astype(str) + " ha) for " + d.loc[over, "crop"]))
    w = d[d["crop"].isin(WATCHED)].groupby(["municipality_id", "year", "crop"], as_index=False)["planted"].sum()
    w = w.sort_values(["municipality_id", "crop", "year"])
    prev = w.groupby(["municipality_id", "crop"])["planted"].shift()
    gap = w["year"] - w.groupby(["municipality_id", "crop"])["year"].shift()
    jump = (gap == 1) & (pd.concat([w["planted"], prev], axis=1).max(axis=1) >= 500) & ((w["planted"] > 3 * prev) | (w["planted"] < prev / 3))
    jump = jump.fillna(False)
    flags.append(flag(w[jump], "minagricultura", "CropAreas", "planted", "break", w.loc[jump, "planted"].values,
                      w.loc[jump, "crop"] + ": " + prev[jump].round(0).astype(int).astype(str) + " ha the year before"))

    c = coca.melt(id_vars=["codmpio"], value_vars=[x for x in coca.columns if re.fullmatch(r"_\d{4}", x)],
                  var_name="year", value_name="hectares")
    c["year"] = c["year"].str[1:].astype(int)
    c["hectares"] = pd.to_numeric(c["hectares"], errors="coerce")
    c["code"] = dane.normalize_code(c["codmpio"])
    bad = ~c["code"].isin(known)
    print(f"  coca: {c['code'].nunique():,} municipalities, {bad.sum():,} rows outside Municipalities "
          f"({sorted(c.loc[bad, 'code'].dropna().unique())})")
    c = c[~bad & c["hectares"].notna()].copy()
    c["municipality_id"] = c["code"].astype(int)
    c = c.groupby(["municipality_id", "year"], as_index=False)["hectares"].sum()

    f = pd.concat([x for x in flags if len(x)], ignore_index=True)
    for (src, kind), n in f.groupby(["source", "kind"]).size().items():
        print(f"  {src} {kind:<14} {n:>8,}")
    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source IN ('minagricultura', 'simci')")
    load(cur, "RelationsAndConclusions.DataQualityFlags", f,
         ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    for t in ("CropAreas", "Crops", "CocaCultivation"):
        cur.execute(f"TRUNCATE TABLE Territorial_Context.{t}")
    load(cur, "Territorial_Context.Crops", crops, ["id", "name", "crop_group", "cycle"])
    load(cur, "Territorial_Context.CropAreas", d,
         ["municipality_id", "year", "semester", "crop_id", "series", "planted", "harvested", "production"])
    load(cur, "Territorial_Context.CocaCultivation", c, ["municipality_id", "year", "hectares"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
