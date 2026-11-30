"""
The control bodies: what they investigate and decide, and what they publish (decision 58).

- RelationsAndConclusions.ProceedingOutcomes: defendants of the Fiscalia (SPOA, "Procesados Fiscalia - V3",
  piva-db2c) for crimes against the public administration and against democratic participation, by municipality and
  year of the facts, stage (Indagacion, Investigacion, Juicio, Ejecucion de Penas) and state (active, inactive).
  A defendant who reached "Ejecucion de Penas" was convicted; an inactive one still in "Indagacion" was archived
  without trial. Conviction and impunity rates by municipality and government are read from this table.
- RelationsAndConclusions.ControlSources: every control-body dataset found on datos.gov.co (Contraloria General
  and territorial comptrollers, Procuraduria, Fiscalia, Auditoria), with its rows and last update: what exists and
  what is missing. Procuraduria disciplinary sanctions are already in State_Action.Sanctions (SIRI).

Run:  python -m panel.control
"""
import requests
import pandas as pd

from panel.load_db import connect, load
from panel.socrata import app_token, query

TITLES = "(upper(titulo_delito) like '%ADMINISTRACION%PUBLICA%' OR upper(titulo_delito) like '%PARTICIPACION DEMOCRATICA%')"
CONTROL_QUERIES = ["contraloria", "contraloria departamental", "contraloria municipal", "contraloria general",
                   "procuraduria", "auditoria general de la republica", "responsabilidad fiscal", "hallazgos fiscales",
                   "fiscalia general de la nacion"]


def outcomes(token) -> pd.DataFrame:
    d = query("piva-db2c", "cod_dane_hecho_origen, a_o_hecho_origen, titulo_delito, etapa, estado, count(*) as persons",
              where=TITLES, group="cod_dane_hecho_origen, a_o_hecho_origen, titulo_delito, etapa, estado", token=token)
    d["municipality_id"] = pd.to_numeric(d["cod_dane_hecho_origen"], errors="coerce")
    d["year"] = pd.to_numeric(d["a_o_hecho_origen"], errors="coerce")
    d["persons"] = pd.to_numeric(d["persons"], errors="coerce").astype(int)
    title = d["titulo_delito"].astype(str).str.upper()
    d["crime_title"] = title.where(~title.str.contains("ADMINISTRACION"), "PUBLIC ADMINISTRATION")
    d.loc[title.str.contains("PARTICIPACION"), "crime_title"] = "DEMOCRATIC PARTICIPATION"
    d["stage"] = d["etapa"].astype(str).str.slice(0, 40)
    d["status"] = d["estado"].astype(str).str.slice(0, 20)
    bad = d["municipality_id"].isna() | d["year"].isna()
    print(f"  Fiscalia defendants: {d['persons'].sum():,}; without municipality or year (not loaded): "
          f"{d.loc[bad, 'persons'].sum():,}")
    d = d[~bad].astype({"municipality_id": int, "year": int})
    d = d.groupby(["municipality_id", "year", "crime_title", "stage", "status"], as_index=False)["persons"].sum()
    s = d.groupby(["crime_title", "stage"])["persons"].sum()
    print(s.to_string())
    return d


def sources() -> pd.DataFrame:
    rows, seen = [], set()
    for q in CONTROL_QUERIES:
        r = requests.get("https://api.us.socrata.com/api/catalog/v1",
                         params={"domains": "www.datos.gov.co", "q": q, "limit": 100}, timeout=120).json()
        for x in r.get("results", []):
            res = x["resource"]
            attribution = (res.get("attribution") or "")
            if res["id"] in seen or not any(k in (res["name"] + " " + attribution).upper()
                                            for k in ("CONTRALOR", "PROCURADUR", "FISCAL", "AUDITOR")):
                continue
            seen.add(res["id"])
            rows.append({"dataset": res["id"], "name": res["name"][:255], "publisher": attribution[:255],
                         "updated": (res.get("updatedAt") or "")[:10] or None,
                         "kind": res.get("type", "")[:40]})
    s = pd.DataFrame(rows)
    print(f"  control-body datasets on datos.gov.co: {len(s):,}")
    return s


def main():
    token = app_token()
    o = outcomes(token)
    s = sources()
    db = connect()
    cur = db.cursor()
    for t in ("RelationsAndConclusions.ProceedingOutcomes", "RelationsAndConclusions.ControlSources"):
        cur.execute(f"TRUNCATE TABLE {t}")
    load(cur, "RelationsAndConclusions.ProceedingOutcomes", o,
         ["municipality_id", "year", "crime_title", "stage", "status", "persons"])
    load(cur, "RelationsAndConclusions.ControlSources", s, ["dataset", "name", "publisher", "updated", "kind"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
