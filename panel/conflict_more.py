"""
Landmines and land restitution, by municipality.

    python -m panel.conflict_more

Sources (datos.gov.co):
- Descontamina Colombia (Presidencia), "Eventos Minas Antipersonal en Colombia" (sgp4-3e6k): every
  landmine event, 1990-2023: accidents (antipersonnel mines, unexploded ordnance) and incidents
  (military demining, seizures, suspected minefields, factories), with year, month and urban or rural area.
- Descontamina, "Situacion Victimas Minas Antipersonal en Colombia" (yhxn-eqqw): each victim of an
  accident, with year, month, condition (civilian or public force), outcome (dead or injured), sex and age
  range. No victim is named in the source.
- Unidad de Restitucion de Tierras, "Estadisticas Solicitudes Restitucion Discriminadas Municipios"
  (s87b-tjcc): land restitution requests, plots and people per municipality of the plot, as of the cut-off
  (a stock, not a series).

CNMH also records landmine events (Physical_violence.ViolenceEvents, modality MI); Descontamina is a second
source for the same facts, and the two are compared, not added.

Validation (DataQualityFlags, source 'descontamina' and 'urt'):
- a code that is not a municipality: not loaded, printed;
- a year outside 1990 and the cut-off: error, not loaded.

Loads Physical_violence.LandmineEvents, LandmineVictims and Territorial_Context.RestitutionClaims.
"""
from pathlib import Path

import pandas as pd

from panel import dane
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "conflict_more"
FILES = {"events.csv": "sgp4-3e6k", "victims.csv": "yhxn-eqqw", "restitution.csv": "s87b-tjcc"}


def download():
    from panel.socrata import app_token, query
    CACHE.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, ds in FILES.items():
        if not (CACHE / name).exists():
            query(ds, "*", order=":id", token=app_token()).to_csv(CACHE / name, index=False)
        out[name] = pd.read_csv(CACHE / name, dtype=str)
    return out


def keep(df, code_col, year_col, known, label):
    df = df.copy()
    df["code"] = dane.normalize_code(df[code_col])
    df["year"] = pd.to_numeric(df[year_col], errors="coerce") if year_col else 0
    bad = ~df["code"].isin(known) | (df["year"].isna() if year_col else False)
    print(f"  {label}: {len(df):,} rows, {bad.sum():,} without a municipality or year, not loaded")
    df = df[~bad].copy()
    df["municipality_id"] = df["code"].astype(int)
    return df


def main():
    f = download()
    known = set(dane.municipalities()["cod_mpio"])
    e = keep(f["events.csv"], "codigo_dane_municipio", "a_o", known, "landmine events")
    e = e.assign(month=pd.to_numeric(e["mes"].str[:2], errors="coerce").astype("Int64"),
                 event_type=e["tipo_evento"].str.strip().str.slice(0, 80), event_class=e["evento"].str.strip().str.slice(0, 20),
                 place_type=e["tipo_lugar"].str.strip().str.slice(0, 60), area=e["tipo_area"].str.strip().str.slice(0, 20))
    e["id"] = range(1, len(e) + 1)
    v = keep(f["victims.csv"], "codigodanemunicipio", "ano", known, "landmine victims")
    v = v.assign(month=pd.to_numeric(v["mes"].str[:2], errors="coerce").astype("Int64"),
                 condition=v["condicion"].str.strip().str.slice(0, 40), outcome=v["estado"].str.strip().str.slice(0, 20),
                 sex=v["genero"].str.strip().str.slice(0, 20), age_range=v["rangoedad"].str.strip().str.slice(0, 40),
                 ethnic_group=v["grupoetnico"].str.strip().str.slice(0, 60), event_type=v["tipoevento"].str.strip().str.slice(0, 80),
                 area=v["tipoarea"].str.strip().str.slice(0, 20), activity=v["actividad"].str.strip().str.slice(0, 120))
    v["id"] = range(1, len(v) + 1)
    r = keep(f["restitution.csv"], "codigodanemunicipiopredio", None, known, "restitution requests")
    for c in ("numerodesolicitudes", "numerodepredios", "numpersonas"):
        r[c] = pd.to_numeric(r[c], errors="coerce")
    r = r.groupby("municipality_id", as_index=False)[["numerodesolicitudes", "numerodepredios", "numpersonas"]].sum()
    r = r.rename(columns={"numerodesolicitudes": "requests", "numerodepredios": "plots", "numpersonas": "people"})
    print(f"  events {e['event_class'].value_counts().to_dict()}; victims {v['outcome'].value_counts().to_dict()}; "
          f"restitution {r['requests'].sum():,.0f} requests in {len(r):,} municipalities")

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("Physical_violence.LandmineEvents", "Physical_violence.LandmineVictims", "Territorial_Context.RestitutionClaims"):
        cur.execute(f"TRUNCATE TABLE {t}")
    load(cur, "Physical_violence.LandmineEvents", e,
         ["id", "municipality_id", "year", "month", "event_type", "event_class", "place_type", "area"])
    load(cur, "Physical_violence.LandmineVictims", v,
         ["id", "municipality_id", "year", "month", "event_type", "condition", "outcome", "sex", "age_range", "ethnic_group",
          "area", "activity"])
    load(cur, "Territorial_Context.RestitutionClaims", r, ["municipality_id", "requests", "plots", "people"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
