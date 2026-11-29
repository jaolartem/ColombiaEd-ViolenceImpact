"""
The rest of the Police's crime records (SIEDCO, MinDefensa / DIJIN): theft, extortion, kidnapping,
threats and illegal mines, by municipality and day.

    python -m panel.police_more          # download (cached in cache/police), validate and load

Datasets (datos.gov.co):
- 4rxi-8m8d theft from persons, 2003 onwards (no weapon, no stolen object);
- 6sqw-8cg5 theft from commerce and residences, 9vha-vh9n theft of cars and motorcycles, d4fr-sbn2
  cattle theft, theft from financial entities and road piracy, 2010-2025, each with the weapon or means
  used (arma de fuego, arma blanca, contundentes, escopolamina, sin empleo de armas, ...);
- q2ib-t9am extortion and d7zw-hpf4 kidnapping (with its type), 2003 onwards;
- meew-mguv threats, 2010-2025, with the weapon or means;
- gr35-i7pm illegal mines intervened, 2010 onwards.

Theft from persons is under-reported (decision 45): its level is not read as theft; mobile phone theft
comes from the CRC and the Police when they answer (decision 46).

Each record keeps its crime and its weapon (catalogs PoliceCrimes, Weapons) and is read by day, so it
falls in the government in office on its date.

Validation (DataQualityFlags, source 'police', table PoliceRecords):
- a code that is not a municipality, or a date that cannot be read: not loaded, printed;
- a date after the dataset's cut-off: error, not loaded.

Loads RelationsAndConclusions.PoliceCrimes, Weapons and PoliceRecords.
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

from panel import dane
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "police"
# dataset -> (fixed crime code or None when the dataset names it, municipality column, has weapon)
DATASETS = {
    "4rxi-8m8d": ("theft_persons", "cod_muni", False),
    "6sqw-8cg5": (None, "codigo_dane", True),
    "9vha-vh9n": (None, "codigo_dane", True),
    "d4fr-sbn2": (None, "codigo_dane", True),
    "q2ib-t9am": ("extortion", "cod_muni", False),
    "d7zw-hpf4": (None, "cod_muni", False),
    "meew-mguv": ("threats", "codigo_dane", True),
    "gr35-i7pm": ("illegal_mine_intervened", "cod_muni", False),
}


def plain(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", s).strip()


def crime_code(text):
    p = plain(text)
    for rx, code in ((r"COMERCI", "theft_commerce"), (r"RESIDENC", "theft_residences"), (r"AUTOMOTOR", "theft_cars"),
                     (r"MOTOCICLET", "theft_motorcycles"), (r"ABIGEATO", "theft_cattle"), (r"FINANCIER", "theft_financial"),
                     (r"PIRATERIA", "road_piracy"), (r"EXTORSIVO", "kidnapping_extortive"), (r"SIMPLE", "kidnapping_simple")):
        if re.search(rx, p):
            return code
    return "kidnapping_other" if "SECUESTRO" in p else None


def download():
    from panel.socrata import app_token, query
    CACHE.mkdir(parents=True, exist_ok=True)
    frames = []
    for ds, (fixed, mcol, weapon) in DATASETS.items():
        path = CACHE / f"{ds}.csv"
        if not path.exists():
            query(ds, "*", order=":id", token=app_token()).to_csv(path, index=False)
        d = pd.read_csv(path, dtype=str)
        crime = d["tipo_de_hurto"] if "tipo_de_hurto" in d else d["tipo_delito"] if "tipo_delito" in d else None
        frames.append(pd.DataFrame({
            "dataset": ds,
            "crime": [fixed] * len(d) if fixed else crime.map(crime_code),
            "code": d[mcol].astype(str).str[:5],
            "date": d["fecha_hecho"],
            "weapon": d["armas_medios"].map(plain) if weapon else "NO REGISTRADO EN LA FUENTE",
            "cases": pd.to_numeric(d["cantidad"], errors="coerce"),
        }))
        print(f"  {ds}: {len(d):,} rows", flush=True)
    return pd.concat(frames, ignore_index=True)


def main():
    p = download()
    known = set(dane.municipalities()["cod_mpio"])
    p["code"] = dane.normalize_code(p["code"])
    iso = pd.to_datetime(p["date"], format="ISO8601", errors="coerce")
    dmy = pd.to_datetime(p["date"], format="%d/%m/%Y", errors="coerce")
    p["day"] = iso.where(p["date"].str.contains("T", na=False), dmy).dt.date
    bad = ~p["code"].isin(known) | p["day"].isna() | p["crime"].isna() | p["cases"].isna()
    print(f"  not loaded: {bad.sum():,} rows ({p.loc[bad, 'cases'].sum():,.0f} cases) with no municipality, date or crime")
    p = p[~bad].copy()
    future = pd.to_datetime(p["day"]) > pd.Timestamp.today()
    p["municipality_id"] = p["code"].astype(int)
    f = p[future]
    flags = pd.DataFrame({"source": "police", "source_table": "PoliceRecords", "column_name": "day",
                          "municipality_id": f["municipality_id"].values, "period": f["day"].astype(str).values,
                          "kind": "error", "value": f["cases"].values, "note": ("date after today in " + f["dataset"]).values})
    p = p[~future]
    crimes = pd.DataFrame({"code": sorted(p["crime"].unique())})
    crimes["id"] = range(1, len(crimes) + 1)
    weapons = pd.DataFrame({"name": sorted(p["weapon"].unique())})
    weapons["id"] = range(1, len(weapons) + 1)
    p["crime_id"] = p["crime"].map(dict(zip(crimes["code"], crimes["id"])))
    p["weapon_id"] = p["weapon"].map(dict(zip(weapons["name"], weapons["id"])))
    p = p.groupby(["municipality_id", "day", "crime_id", "weapon_id"], as_index=False)["cases"].sum()
    p["cases"] = p["cases"].astype(int)
    for c, g in p.merge(crimes, left_on="crime_id", right_on="id").groupby("code")["cases"].sum().items():
        print(f"  {c:<26} {g:>10,}")

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source = 'police' AND source_table = 'PoliceRecords'")
    if len(flags):
        load(cur, "RelationsAndConclusions.DataQualityFlags", flags,
             ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    for t in ("PoliceRecords", "PoliceCrimes", "Weapons"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.PoliceCrimes", crimes, ["id", "code"])
    load(cur, "RelationsAndConclusions.Weapons", weapons, ["id", "name"])
    load(cur, "RelationsAndConclusions.PoliceRecords", p, ["municipality_id", "day", "crime_id", "weapon_id", "cases"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
