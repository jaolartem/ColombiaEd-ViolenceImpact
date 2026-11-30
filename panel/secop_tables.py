"""
Raw SECOP II datasets loaded as typed tables, one row per source record, keyed by the source's own id.

- Territorial_Context.SecopContracts      jbjy-vk9h  one row per contract: entity, process, parties (contractor,
                                                     spending officer, supervisor, payment officer), type, modality,
                                                     status, dates, value and paid, funding sources, UNSPSC, the
                                                     school-service class (panel.school_services) and the object.
- Territorial_Context.SecopProcesses      p6dx-8zbt  one row per process: base price, invited and responding
                                                     suppliers (a measure of competition), award and awardee.
- Territorial_Context.SecopBidders        hgi6-6wh3  who bid in each process.
- Territorial_Context.SecopContractEvents cb9c-h8sn, u99c-7mfm  additions and suspensions of contracts.
- Territorial_Context.SecopFines          4n4q-k399 (SECOP I), it5q-hg94 (SECOP II)  fines and sanctions on contractors.

Parties are referenced by Territorial_Context.Parties.id (panel.parties must run first). Bank fields were never
downloaded. Values below zero or above 10 trillion pesos are not loaded.

Run:  python -m panel.secop_tables [contracts|processes|bidders|events|fines|all]
"""
import json
import sys

import pandas as pd

from panel.load_db import connect, load
from panel.parties import CONTRACTOR, ROLES, document, kind_of, raw_parts

MAX_VALUE = 1e13


def party_ids() -> dict:
    db = connect()
    p = pd.read_sql("SELECT id, document, secop_code FROM Territorial_Context.Parties", db)
    db.close()
    ids = dict(zip(p["document"].dropna(), p.loc[p["document"].notna(), "id"]))
    ids.update({"G" + s: i for s, i in zip(p["secop_code"].dropna(), p.loc[p["secop_code"].notna(), "id"])})
    return ids


def money(s: pd.Series) -> pd.Series:
    v = pd.to_numeric(s, errors="coerce")
    return v.where((v >= 0) & (v <= MAX_VALUE))


def day(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce").dt.date


def url(s: pd.Series) -> pd.Series:
    return s.astype(str).str.extract(r"(https?://[^\s'\"]+)", expand=False).str.slice(0, 255)


def contracts():
    ids = party_ids()
    schools = pd.read_parquet("cache/school_services/candidates.parquet", columns=["id_contrato", "service"])
    schools = schools[schools["service"] != "none"].drop_duplicates("id_contrato").set_index("id_contrato")["service"]
    frames = []
    for i, f in enumerate(raw_parts("jbjy-vk9h"), 1):
        d = pd.read_parquet(f)
        c_t, c_d, _ = CONTRACTOR
        doc = document(d[c_t], d[c_d])
        group = kind_of(d[c_t], doc.fillna(""), d["es_grupo"]).eq("group")
        code = d["codigo_proveedor"].astype(str).str.replace(r"\D", "", regex=True)
        key = doc.where(~(group & code.str.len().ge(5)), "G" + code)
        out = pd.DataFrame({
            "id": d["id_contrato"].astype(str).str.slice(0, 40),
            "process_id": d["proceso_de_compra"].astype(str).str.slice(0, 40),
            "reference": d["referencia_del_contrato"].astype(str).str.strip().str.slice(0, 120),
            "entity_nit": document(pd.Series("NIT", index=d.index), d["nit_entidad"]),
            "entity_name": d["nombre_entidad"].astype(str).str.strip().str.slice(0, 255),
            "contract_type": d["tipo_de_contrato"].astype(str).str.slice(0, 60),
            "modality": d["modalidad_de_contratacion"].astype(str).str.slice(0, 80),
            "status": d["estado_contrato"].astype(str).str.slice(0, 40),
            "signed": day(d["fecha_de_firma"]),
            "starts": day(d["fecha_de_inicio_del_contrato"]),
            "ends": day(d["fecha_de_fin_del_contrato"]),
            "value": money(d["valor_del_contrato"]),
            "paid": money(d["valor_pagado"]),
            "days_added": pd.to_numeric(d["dias_adicionados"], errors="coerce").clip(lower=0, upper=99999),
            "unspsc": d["codigo_de_categoria_principal"].astype(str).str.replace(r"^V1\.", "", regex=True).str.slice(0, 20),
            "spend_kind": d["destino_gasto"].astype(str).str.slice(0, 20),
            "funds_pgn": money(d["presupuesto_general_de_la_nacion_pgn"]),
            "funds_sgp": money(d["sistema_general_de_participaciones"]),
            "funds_sgr": money(d["sistema_general_de_regal_as"]),
            "funds_territorial": money(d["recursos_propios_alcald_as_gobernaciones_y_resguardos_ind_genas_"]),
            "funds_credit": money(d["recursos_de_credito"]),
            "funds_own": money(d["recursos_propios"]),
            "post_conflict": d["espostconflicto"].astype(str).str.upper().str.startswith("S").astype(int),
            "contractor_id": key.map(ids),
            "object": (d["objeto_del_contrato"].fillna(d["descripcion_del_proceso"]).astype(str)
                       .str.replace(r"\s+", " ", regex=True).str.strip().str.slice(0, 1000)),
            "url": url(d["urlproceso"]),
        })
        for role, (t, c, _) in ROLES.items():
            out[f"{role}_id"] = document(d[t], d[c]).map(ids)
        out["school_service"] = out["id"].map(schools)
        frames.append(out)
        print(f"  contracts part {i}", flush=True)
    c = pd.concat(frames, ignore_index=True)
    dup = c["id"].duplicated(keep="last")
    c = c[~dup]
    for col in ["contractor_id", "spending_officer_id", "supervisor_id", "payment_officer_id"]:
        c[col] = c[col].astype("Int64")
    c["days_added"] = c["days_added"].astype("Int64")
    print(f"  contracts: {len(c):,} ({dup.sum():,} repeated ids dropped); with a contractor party: "
          f"{c['contractor_id'].notna().mean():.1%}; school services: {c['school_service'].notna().sum():,}")
    cols = ["id", "process_id", "reference", "entity_nit", "entity_name", "contract_type", "modality", "status",
            "signed", "starts", "ends", "value", "paid", "days_added", "unspsc", "spend_kind", "funds_pgn",
            "funds_sgp", "funds_sgr", "funds_territorial", "funds_credit", "funds_own", "post_conflict",
            "contractor_id", "spending_officer_id", "supervisor_id", "payment_officer_id", "school_service",
            "object", "url"]
    write("SecopContracts", c, cols)


def processes():
    ids = party_ids()
    frames = []
    for i, f in enumerate(raw_parts("p6dx-8zbt"), 1):
        d = pd.read_parquet(f)
        num = lambda col: pd.to_numeric(d[col], errors="coerce")
        out = pd.DataFrame({
            "id": d["id_del_proceso"].astype(str).str.slice(0, 40),
            "reference": d["referencia_del_proceso"].astype(str).str.strip().str.slice(0, 120),
            "entity_nit": document(pd.Series("NIT", index=d.index), d["nit_entidad"]),
            "entity_name": d["entidad"].astype(str).str.strip().str.slice(0, 255),
            "modality": d["modalidad_de_contratacion"].astype(str).str.slice(0, 80),
            "contract_type": d["tipo_de_contrato"].astype(str).str.slice(0, 60),
            "phase": d["fase"].astype(str).str.slice(0, 60),
            "status": d["estado_del_procedimiento"].astype(str).str.slice(0, 60),
            "published": day(d["fecha_de_publicacion_del"]),
            "awarded_on": day(d["fecha_adjudicacion"]),
            "base_price": money(d["precio_base"]),
            "awarded_value": money(d["valor_total_adjudicacion"]),
            "invited": num("proveedores_invitados").astype("Int64"),
            "interested": num("proveedores_que_manifestaron").astype("Int64"),
            "responses": num("respuestas_al_procedimiento").astype("Int64"),
            "unique_bidders": num("proveedores_unicos_con").astype("Int64"),
            "awarded": d["adjudicado"].astype(str).str.upper().str.startswith("S").astype(int),
            "awardee_id": document(pd.Series("NIT", index=d.index), d["nit_del_proveedor_adjudicado"]).map(ids).astype("Int64"),
            "unspsc": d["codigo_principal_de_categoria"].astype(str).str.replace(r"^V1\.", "", regex=True).str.slice(0, 20),
            "name": d["nombre_del_procedimiento"].astype(str).str.replace(r"\s+", " ", regex=True).str.slice(0, 500),
            "url": url(d["urlproceso"]),
        })
        frames.append(out)
        print(f"  processes part {i}", flush=True)
    p = pd.concat(frames, ignore_index=True)
    dup = p["id"].duplicated(keep="last")
    p = p[~dup]
    print(f"  processes: {len(p):,} ({dup.sum():,} repeated ids dropped); awarded: {p['awarded'].sum():,}")
    write("SecopProcesses", p, list(p.columns))


def bidders():
    ids = party_ids()
    frames = []
    for f in raw_parts("hgi6-6wh3"):
        d = pd.read_parquet(f, columns=["id_procedimiento", "nit_proveedor", "fecha_publicaci_n"])
        frames.append(pd.DataFrame({
            "process_id": d["id_procedimiento"].astype(str).str.slice(0, 40),
            "party_id": document(pd.Series("NIT", index=d.index), d["nit_proveedor"]).map(ids),
        }))
    b = pd.concat(frames, ignore_index=True).dropna().drop_duplicates()
    b["party_id"] = b["party_id"].astype(int)
    print(f"  bidders: {len(b):,} process-party pairs")
    write("SecopBidders", b, ["process_id", "party_id"])


def events():
    frames = []
    for f in raw_parts("cb9c-h8sn"):
        d = pd.read_parquet(f, columns=["id_contrato", "tipo", "descripcion", "fecharegistro"])
        frames.append(pd.DataFrame({"contract_id": d["id_contrato"].astype(str).str.slice(0, 40), "event": "addition",
                                    "kind": d["tipo"].astype(str).str.slice(0, 80), "on_date": day(d["fecharegistro"]),
                                    "detail": d["descripcion"].astype(str).str.slice(0, 500)}))
    for f in raw_parts("u99c-7mfm"):
        d = pd.read_parquet(f, columns=["id_contrato", "tipo", "fecha_de_aprobacion", "proposito_de_la_modificacion"])
        frames.append(pd.DataFrame({"contract_id": d["id_contrato"].astype(str).str.slice(0, 40), "event": "suspension",
                                    "kind": d["tipo"].astype(str).str.slice(0, 80), "on_date": day(d["fecha_de_aprobacion"]),
                                    "detail": d["proposito_de_la_modificacion"].astype(str).str.slice(0, 500)}))
    e = pd.concat(frames, ignore_index=True).reset_index(drop=True)
    e["id"] = e.index + 1
    print(f"  contract events: {len(e):,} {e['event'].value_counts().to_dict()}")
    write("SecopContractEvents", e, ["id", "contract_id", "event", "kind", "on_date", "detail"])


def fines():
    ids = party_ids()
    one = pd.concat([pd.read_parquet(f) for f in raw_parts("4n4q-k399")])
    two = pd.concat([pd.read_parquet(f) for f in raw_parts("it5q-hg94")])
    a = pd.DataFrame({"system": "SECOPI", "entity_nit": document(pd.Series("NIT", index=one.index), one["nit_entidad"]),
                      "party_id": document(pd.Series("NIT", index=one.index), one["documento_contratista"]).map(ids),
                      "contract_ref": one["numero_de_contrato"].astype(str).str.slice(0, 120),
                      "resolution": one["numero_de_resolucion"].astype(str).str.slice(0, 120),
                      "value": money(one["valor_sancion"]), "on_date": day(one["fecha_de_firmeza"]),
                      "kind": "fine or sanction"})
    b = pd.DataFrame({"system": "SECOPII", "entity_nit": None,
                      "party_id": None,
                      "contract_ref": two["id_contrato"].astype(str).str.slice(0, 120),
                      "resolution": two["numero_de_acto"].astype(str).str.slice(0, 120),
                      "value": money(two["valor"]), "on_date": day(two["fecha_evento"]),
                      "kind": two["tipo_de_sancion"].astype(str).str.slice(0, 80)})
    x = pd.concat([a, b], ignore_index=True).reset_index(drop=True)
    x["id"] = x.index + 1
    x["party_id"] = x["party_id"].astype("Int64")
    print(f"  fines: {len(x):,} {x['system'].value_counts().to_dict()}; with a party: {x['party_id'].notna().sum():,}")
    write("SecopFines", x, ["id", "system", "entity_nit", "party_id", "contract_ref", "resolution", "value", "on_date", "kind"])


def write(table: str, df: pd.DataFrame, cols: list):
    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute(f"TRUNCATE TABLE Territorial_Context.{table}")
    n = load(cur, f"Territorial_Context.{table}", df, cols)
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()
    if n != len(df):
        print(f"  WARNING: {table}: {len(df):,} rows built, {n:,} loaded")


if __name__ == "__main__":
    steps = {"contracts": contracts, "processes": processes, "bidders": bidders, "events": events, "fines": fines}
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, fn in steps.items():
        if arg in (name, "all"):
            fn()
