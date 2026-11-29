"""
Disciplinary sanctions in force against public servants: the Procuraduria's SIRI record.

    python -m panel.sanctions

Source: Procuraduria General de la Nacion, "Antecedentes de SIRI" (datos.gov.co iaeu-rcn6): every
sanction registered in the Sistema de Informacion de Registro de Sanciones y Causas de Inhabilidad that is
still in force, 41,951 rows. It is a register of what is in force, not a history: a sanction that has
expired is no longer in it, so it counts sanctions in force today by the date they took effect.

Who is named (decision 42): servants, members of the public force, contractors and private persons
exercising a public function, sanctioned in that role, keep their name and identity number, so the same
person can be followed across contracts and sanctions. Sanctions on liberal professions (no public role)
are kept without the person.

The place of the facts and the sanctioned entity's place are given by name and matched to DANE
(panel.indepaz.match_municipalities).

Validation (DataQualityFlags, source 'procuraduria', table Sanctions):
- a date of legal effect that cannot be read: missing, loaded without it;
- a place of the facts that matches no municipality: printed, loaded without municipality.

Loads State_Action.SanctionTypes and Sanctions.
"""
from pathlib import Path

import pandas as pd

from panel import indepaz
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "procuraduria"
PUBLIC_ROLE = {"MIEMBRO DE LA FUERZA PUBLICA", "SERVIDOR PUBLICO", "PARTICULAR QUE EJERCE FUNCION PUBLICA", "CONTRATISTA"}


def place(df, dep, mun):
    places = df[[dep, mun]].drop_duplicates().rename(columns={dep: "department", mun: "municipality"})
    matched, unmatched = indepaz.match_municipalities(places.assign(day=None))
    places["code"] = matched["cod_mpio"].values
    out = df.merge(places.rename(columns={"department": dep, "municipality": mun}), on=[dep, mun], how="left")["code"]
    return pd.to_numeric(out, errors="coerce").astype("Int64").values, unmatched


def main():
    path = CACHE / "siri.csv"
    if not path.exists():
        from panel.socrata import app_token, query
        CACHE.mkdir(parents=True, exist_ok=True)
        query("iaeu-rcn6", "*", order=":id", token=app_token()).to_csv(path, index=False)
    d = pd.read_csv(path, dtype=str)
    d["role"] = d["calidad_persona"].map(indepaz.key).str.upper()
    named = d["role"].isin(PUBLIC_ROLE)
    d["facts_municipality_id"], unmatched = place(d, "lugar_hechos_departamento", "lugar_hechos_municipio")
    d["entity_municipality_id"], _ = place(d, "entidad_departamento", "entidad_municipio")
    print(f"  {len(d):,} sanctions; {pd.isna(d['facts_municipality_id']).sum():,} without a municipality of the facts "
          f"({len(unmatched):,} places unmatched)")
    d["effective"] = pd.to_datetime(d["fecha_efectos_juridicos"], format="%d/%m/%Y", errors="coerce").dt.date
    for c in ("duracion_anos", "duracion_mes", "duracion_dias"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["duration_days"] = (d["duracion_anos"].fillna(0) * 365 + d["duracion_mes"].fillna(0) * 30 + d["duracion_dias"].fillna(0)).round()
    d.loc[d[["duracion_anos", "duracion_mes", "duracion_dias"]].isna().all(axis=1), "duration_days"] = None
    name = d[["primer_nombre", "segundo_nombre", "primer_apellido", "segundo_apellido"]].fillna("").agg(" ".join, axis=1)
    d["person_name"] = name.str.replace(r"\s+", " ", regex=True).str.strip().where(named)
    d["person_document"] = d["numero_identificacion"].where(named)
    d["kind"] = d["sanciones"].fillna("SIN INFORMACION").str.strip().str.slice(0, 200)
    types = pd.DataFrame({"name": sorted(d["kind"].unique())})
    types["id"] = range(1, len(types) + 1)
    d["sanction_type_id"] = d["kind"].map(dict(zip(types["name"], types["id"])))
    d["id"] = range(1, len(d) + 1)
    for c, n in (("cargo", 200), ("entidad_sancionado", 255), ("autoridad", 255), ("providencia", 120), ("numero_proceso", 80),
                 ("numero_siri", 40), ("tipo_inhabilidad", 40), ("role", 60)):
        d[c] = d[c].astype("string").str.strip().str.slice(0, n)
    nodate = d["effective"].isna() & pd.notna(d["facts_municipality_id"])
    f = d[nodate]
    flags = pd.DataFrame({"source": "procuraduria", "source_table": "Sanctions", "column_name": "effective",
                          "municipality_id": f["facts_municipality_id"].astype(int).values, "period": "unknown",
                          "kind": "missing", "value": None, "note": "date of legal effect cannot be read"})
    print(f"  {named.sum():,} sanctions on people in a public role (named); {(~named).sum():,} not named")

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source = 'procuraduria'")
    if len(flags):
        load(cur, "RelationsAndConclusions.DataQualityFlags", flags,
             ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    for t in ("Sanctions", "SanctionTypes"):
        cur.execute(f"TRUNCATE TABLE State_Action.{t}")
    load(cur, "State_Action.SanctionTypes", types, ["id", "name"])
    load(cur, "State_Action.Sanctions", d.rename(columns={"numero_siri": "siri_number", "tipo_inhabilidad": "regime",
                                                         "cargo": "position", "entidad_sancionado": "entity",
                                                         "autoridad": "authority", "providencia": "ruling",
                                                         "numero_proceso": "case_number"}),
         ["id", "siri_number", "regime", "role", "position", "entity", "entity_municipality_id", "facts_municipality_id",
          "sanction_type_id", "duration_days", "effective", "authority", "ruling", "case_number", "person_name", "person_document"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
