"""
Who governed and who financed campaigns (decision 53, renamed by 57: influence group analysis).

- Territorial_Context.PublicOffices: politically exposed persons (Funcion Publica, PEP list 3qxn-uc22): document,
  office, entity and dates. A mayor or governor is placed in the municipality whose NIT they sign for as spending
  officer in SECOP II (Territorial_Context.PartyRoles), else in the one municipality the entity name names.
- Territorial_Context.CampaignDonations: campaign income of the 2019 territorial elections reported to the CNE
  (Cuentas Claras, jgra-rz2t): candidate, office, place, donor and amount. The 2015 and 2023 elections are not
  published as open data; that is a gap, not a zero.

People are named as the public record names them, in their public role (decisions 42 and 61).

Run:  python -m panel.politics
"""
import pandas as pd

from panel.load_db import connect, load
from panel.names import unit_places
from panel.parties import document, plain
from panel.socrata import app_token, query

OFFICES = r"ALCALDE|GOBERNADOR|CONCEJAL|DIPUTADO|SECRETARIO|PERSONERO|CONTRALOR|GERENTE|DIRECTOR|RECTOR"


def offices(token) -> pd.DataFrame:
    p = query("3qxn-uc22", "numero_documento, nombre_pep, denominacion_cargo, nombre_entidad, fecha_vinculacion, "
                           "fecha_desvinculacion", order=":id", token=token)
    p["document"] = document(pd.Series("CC", index=p.index), p["numero_documento"])
    p["office"] = p["denominacion_cargo"].astype(str).str.strip().str.slice(0, 160)
    p["entity_name"] = p["nombre_entidad"].astype(str).str.strip().str.slice(0, 255)
    p["starts"] = pd.to_datetime(p["fecha_vinculacion"], errors="coerce").dt.date
    p["ends"] = pd.to_datetime(p["fecha_desvinculacion"], errors="coerce").dt.date
    p["name"] = p["nombre_pep"].astype(str).str.strip().str.slice(0, 255)

    db = connect()
    parties = pd.read_sql("SELECT id, document FROM Territorial_Context.Parties WHERE document IS NOT NULL", db)
    signs = pd.read_sql("SELECT p.document, e.municipality_id, SUM(r.contracts) c FROM Territorial_Context.PartyRoles r "
                        "JOIN Territorial_Context.Parties p ON p.id = r.party_id "
                        "JOIN Territorial_Context.ContractingEntities e ON e.nit = r.entity_nit "
                        "WHERE r.role = 'spending_officer' AND r.name_matches = 1 AND e.municipality_id IS NOT NULL "
                        "GROUP BY p.document, e.municipality_id", db)
    mun = pd.read_sql("SELECT id, name FROM RelationsAndConclusions.Municipalities", db)
    db.close()
    p["party_id"] = p["document"].map(dict(zip(parties["document"], parties["id"]))).astype("Int64")
    home = signs.sort_values("c", ascending=False).drop_duplicates("document").set_index("document")["municipality_id"]
    p["municipality_id"] = p["document"].map(home).astype("Int64")
    # fallback: the entity names exactly one municipality ("ALCALDIA MUNICIPAL DE CHINACOTA")
    words = mun.assign(w=mun["name"].map(lambda s: " " + plain(s) + " "))
    words = words[words["w"].str.len() > 6]
    unique = words.drop_duplicates("w", keep=False)
    loose = p["municipality_id"].isna() & p["office"].map(plain).str.contains("ALCALDE")
    for i in p.index[loose]:
        e = " " + plain(p.at[i, "entity_name"]) + " "
        hits = unique[unique["w"].map(lambda w: w in e)]
        if len(hits) == 1:
            p.at[i, "municipality_id"] = int(hits["id"].iloc[0])
    p = p.dropna(subset=["document"]).reset_index(drop=True)
    p["id"] = p.index + 1
    mayors = p["office"].map(plain).str.contains("ALCALDE")
    print(f"  public offices: {len(p):,}; mayors: {mayors.sum():,} ({p.loc[mayors, 'municipality_id'].notna().mean():.0%} "
          f"placed); in SECOP parties: {p['party_id'].notna().mean():.0%}")
    return p


def donations(token) -> pd.DataFrame:
    d = query("jgra-rz2t", "can_identificacion, nombre_candidato, cnd_nombre, cla_nombre, dep_nombre, mun_nombre, "
                           "org_nombre, partido_coalicion, ing_identificacion, nombre_persona, tpe_nombre, ing_valor, "
                           "ing_concepto, ing_fecha_comprobante", order=":id", token=token)
    out = pd.DataFrame({
        "election_year": 2019,
        "office": d["cla_nombre"].astype(str).str.strip().str.slice(0, 80),
        "department": d["dep_nombre"].astype(str).str.strip().str.slice(0, 100),
        "municipality": d["mun_nombre"].astype(str).str.strip().str.slice(0, 100),
        "candidate_document": document(pd.Series("CC", index=d.index), d["can_identificacion"]),
        "candidate_name": d["nombre_candidato"].astype(str).str.strip().str.slice(0, 255),
        "party_name": d["partido_coalicion"].fillna(d["org_nombre"]).astype(str).str.strip().str.slice(0, 255),
        "donor_document": document(pd.Series("NIT", index=d.index), d["ing_identificacion"]),
        "donor_name": d["nombre_persona"].astype(str).str.strip().str.slice(0, 255),
        "donor_kind": d["tpe_nombre"].astype(str).str.strip().str.slice(0, 80),
        "concept": d["ing_concepto"].astype(str).str.strip().str.slice(0, 255),
        # the CNE writes amounts with two implied decimals: 99.75% of them end in 00 (a 585,000-peso JAL
        # donation is "58500000"); in pesos the 2019 total is about 535 billion, not 53 trillion
        "value": pd.to_numeric(d["ing_valor"], errors="coerce") / 100,
        "received": pd.to_datetime(d["ing_fecha_comprobante"], errors="coerce").dt.date,
    })
    out["municipality_id"] = unit_places(out).astype("Int64") if len(out) else None
    db = connect()
    parties = pd.read_sql("SELECT id, document FROM Territorial_Context.Parties WHERE document IS NOT NULL", db)
    db.close()
    ids = dict(zip(parties["document"], parties["id"]))
    out["donor_party_id"] = out["donor_document"].map(ids).astype("Int64")
    out["candidate_party_id"] = out["candidate_document"].map(ids).astype("Int64")
    out = out.reset_index(drop=True)
    out["id"] = out.index + 1
    print(f"  campaign income rows: {len(out):,}; placed: {out['municipality_id'].notna().mean():.0%}; "
          f"donors that are SECOP parties: {out['donor_party_id'].notna().sum():,}; "
          f"total {out['value'].sum() / 1e9:,.1f} billion pesos")
    return out


def main():
    token = app_token()
    p = offices(token)
    d = donations(token)
    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("PublicOffices", "CampaignDonations"):
        cur.execute(f"TRUNCATE TABLE Territorial_Context.{t}")
    load(cur, "Territorial_Context.PublicOffices", p,
         ["id", "document", "party_id", "name", "office", "entity_name", "municipality_id", "starts", "ends"])
    load(cur, "Territorial_Context.CampaignDonations", d,
         ["id", "election_year", "office", "department", "municipality", "municipality_id", "candidate_document",
          "candidate_party_id", "candidate_name", "party_name", "donor_document", "donor_party_id", "donor_name",
          "donor_kind", "concept", "value", "received"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
