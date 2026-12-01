"""
The index of contracting logics (decision 84, P8): one row of 0/1 flags per school-service contract, and the index by
municipality and year. Flags only, no invented weights (decision 65): the index is the share of the flags that can be
measured which are raised. What cannot be measured for a contract stays NULL, never 0.

| Flag | 1 when | SECOP II from | SECOP I from |
|---|---|---|---|
| direct_award | the modality is a direct award | ContractModalities | ContractModalities |
| single_bidder | a competitive process had one bidder | p6dx `proveedores_unicos_con` | tauh-5jvn bidders of the process |
| short_publication | a competitive process was awarded faster than nine in ten processes of its modality and year | p6dx publication and award dates | NULL: SECOP I has no award date |
| additions | value or term was added | days added (typed contracts on the Drive), SecopContractEvents | f789 additions in value or days |
| sanctioned_contractor | the contractor had a fine (SECOP) or a disciplinary sanction (SIRI) on or before signing | SecopFines, Sanctions | same |
| reciprocal_oversight | the contractor is in a pair that oversees each other's contracts | ReciprocalOversight | same |
| donor_contractor | the contractor gave to a 2019 campaign in the contracting municipality and signed in 2020-2023 | CampaignDonations | same |

A misfiled mayoralty is a property of the entity, not of the contract: it is counted in the index table, not flagged
per contract. Direct awards are not competitive, so single_bidder and short_publication are NULL for them.

Run:  python -m panel.analysis.contract_flags
"""
import pandas as pd
import pyarrow.parquet as pq

from panel.load_db import connect, load
from panel.parties import document, raw_parts
from panel.secop_tables import typed_contracts

FLAGS = ["direct_award", "single_bidder", "short_publication", "additions", "sanctioned_contractor",
         "reciprocal_oversight", "donor_contractor"]


def read(ds: str, cols: list, keep=None) -> pd.DataFrame:
    import time
    out = []
    for f in raw_parts(ds):
        for attempt in range(3):                    # a file streamed from the Drive can fail once and read the next time
            try:
                d = pd.read_parquet(f, columns=[c for c in cols if c in pq.read_schema(f).names])
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(20)
        out.append(d if keep is None else d[keep(d)])
    return pd.concat(out, ignore_index=True)


def q(db, sql):
    return pd.read_sql(sql, db)


def main():
    db = connect()
    c = q(db, "SELECT s.id, s.system, s.entity_nit, s.contract_number, s.process_number, s.signed, s.value, s.service, "
              "s.contractor_document_type, s.contractor_document, s.url, m.kind modality_kind, e.municipality_id "
              "FROM Territorial_Context.SchoolServiceContracts s "
              "LEFT JOIN Territorial_Context.ContractModalities m ON m.id = s.modality_id "
              "LEFT JOIN Territorial_Context.ContractingEntities e ON e.nit = s.entity_nit")
    c["signed"] = pd.to_datetime(c["signed"], errors="coerce")
    c["year"] = c["signed"].dt.year
    two, one = c["system"].eq("SECOPII"), c["system"].eq("SECOPI")
    known = c["modality_kind"].notna()                   # a modality missing from the catalogue measures nothing
    competitive = known & ~c["modality_kind"].isin(["direct_award", "special_regime"])
    c["direct_award"] = c["modality_kind"].eq("direct_award").astype("Int64").where(known)

    # SECOP II: the process each contract came from (p6dx carries the contract id once awarded)
    ids2 = set(c.loc[two, "contract_number"])
    p = read("p6dx-8zbt", ["id_contrato", "modalidad_de_contratacion", "fecha_de_publicacion_del", "fecha_adjudicacion",
                           "proveedores_unicos_con"], keep=lambda d: d["id_contrato"].isin(ids2))
    p = p.drop_duplicates("id_contrato").set_index("id_contrato")
    bidders2 = pd.to_numeric(c["contract_number"].map(p["proveedores_unicos_con"]), errors="coerce")
    pub = pd.to_datetime(c["contract_number"].map(p["fecha_de_publicacion_del"]), errors="coerce")
    award = pd.to_datetime(c["contract_number"].map(p["fecha_adjudicacion"]), errors="coerce")
    c["days_to_award"] = (award - pub).dt.days.where(two)

    # SECOP I: the constancia in the contract's URL leads to its process (f789) and its bidders (tauh-5jvn)
    c["constancia"] = c["url"].astype(str).str.extract(r"numConstancia=([\d-]+)")[0].where(one)
    cons = set(c["constancia"].dropna())
    f = read("f789-7hwg", ["numero_de_constancia", "numero_de_contrato", "valor_total_de_adiciones",
                           "tiempo_adiciones_en_dias", "tiempo_adiciones_en_meses"],
             keep=lambda d: d["numero_de_constancia"].isin(cons))
    f["added"] = ((pd.to_numeric(f["valor_total_de_adiciones"], errors="coerce").fillna(0) > 0) |
                  (pd.to_numeric(f["tiempo_adiciones_en_dias"], errors="coerce").fillna(0) > 0) |
                  (pd.to_numeric(f["tiempo_adiciones_en_meses"], errors="coerce").fillna(0) > 0)).astype(int)
    added1 = f.groupby("numero_de_constancia")["added"].max()
    t = read("tauh-5jvn", ["id_proceso", "num_doc_proponente"], keep=lambda d: d["id_proceso"].isin(cons))
    bidders1 = t.groupby("id_proceso")["num_doc_proponente"].nunique()

    bidders = bidders2.where(two, c["constancia"].map(bidders1))
    c["single_bidder"] = (bidders == 1).astype("Int64").where(competitive & bidders.notna())
    # short: below the 10th percentile of days to award of the same modality and year (SECOP II only)
    p10 = c[two & competitive].groupby(["modality_kind", "year"])["days_to_award"].transform(lambda s: s.quantile(0.10))
    c["short_publication"] = pd.Series(pd.NA, index=c.index, dtype="Int64")
    m = two & competitive & c["days_to_award"].notna()
    c.loc[m, "short_publication"] = (c.loc[m, "days_to_award"] < p10.reindex(c.index)[m]).astype(int)

    sc = typed_contracts(["id", "days_added"])                     # files on the Drive, not a table
    ev = q(db, "SELECT DISTINCT contract_id FROM Territorial_Context.SecopContractEvents WHERE event = 'addition'")
    days = c["contract_number"].map(sc.set_index("id")["days_added"])
    added2 = ((days.fillna(0) > 0) | c["contract_number"].isin(set(ev["contract_id"]))).astype(int)
    known2 = c["contract_number"].isin(set(sc["id"]))
    c["additions"] = pd.Series(pd.NA, index=c.index, dtype="Int64")
    c.loc[two & known2, "additions"] = added2[two & known2]
    a1 = c["constancia"].map(added1)
    c.loc[one & a1.notna(), "additions"] = a1[one & a1.notna()].astype(int)

    # the contractor as a party: by document, the way panel.parties keys it
    parties = q(db, "SELECT id, document FROM Territorial_Context.Parties WHERE document IS NOT NULL")
    key = document(c["contractor_document_type"].fillna(""), c["contractor_document"])
    pid = key.map(parties.assign(document=parties["document"].astype(str)).drop_duplicates("document").set_index("document")["id"])
    fines = q(db, "SELECT party_id, MIN(on_date) first_fine FROM Territorial_Context.SecopFines WHERE party_id IS NOT NULL GROUP BY party_id")
    siri = q(db, "SELECT person_document, MIN(effective) first FROM State_Action.Sanctions WHERE person_document IS NOT NULL GROUP BY person_document")
    first_fine = pd.to_datetime(pid.map(fines.set_index("party_id")["first_fine"]), errors="coerce")
    first_siri = pd.to_datetime(c["contractor_document"].astype(str).map(siri.set_index("person_document")["first"]), errors="coerce")
    c["sanctioned_contractor"] = ((first_fine <= c["signed"]) | (first_siri <= c["signed"])).astype("Int64").where(c["signed"].notna())
    rec = q(db, "SELECT party_a p FROM RelationsAndConclusions.ReciprocalOversight UNION SELECT party_b FROM RelationsAndConclusions.ReciprocalOversight")
    c["reciprocal_oversight"] = pid.isin(set(rec["p"])).astype("Int64").where(pid.notna())
    don = q(db, "SELECT DISTINCT donor_party_id, municipality_id FROM Territorial_Context.CampaignDonations "
                "WHERE election_year = 2019 AND donor_party_id IS NOT NULL AND municipality_id IS NOT NULL")
    pairs = set(zip(don["donor_party_id"], don["municipality_id"]))
    window = c["signed"].between("2020-01-01", "2023-12-31")
    c["donor_contractor"] = pd.Series(pd.NA, index=c.index, dtype="Int64")
    w = window & pid.notna() & c["municipality_id"].notna()
    c.loc[w, "donor_contractor"] = [int((a, b) in pairs) for a, b in zip(pid[w].astype(int), c.loc[w, "municipality_id"].astype(int))]

    F = c[["id"] + FLAGS + ["days_to_award"]].rename(columns={"id": "contract_id"})
    F["days_to_award"] = F["days_to_award"].astype("Int64")
    F["flags_measured"] = F[FLAGS].notna().sum(axis=1)
    F["flags_raised"] = F[FLAGS].fillna(0).astype(int).sum(axis=1)

    # the index by municipality and year: the share of measured flags raised, and each flag's share
    g = c.assign(**{k: F[k].values for k in ["flags_measured", "flags_raised"]}).dropna(subset=["municipality_id", "year"])
    misfiled = q(db, "SELECT DISTINCT u.entity_nit FROM Territorial_Context.ContractingUnitNames n "
                     "JOIN Territorial_Context.ContractingUnits u ON u.id = n.unit_id WHERE n.published_nit <> u.entity_nit")
    g["misfiled_entity"] = g["entity_nit"].isin(set(misfiled["entity_nit"])).astype(int)
    agg = {"contracts": ("id", "size"), "value": ("value", "sum"), "flags_measured": ("flags_measured", "sum"),
           "flags_raised": ("flags_raised", "sum"), "misfiled_entity": ("misfiled_entity", "max")}
    agg.update({f"{k}_share": (k, lambda s: s.astype("Float64").mean()) for k in FLAGS})
    I = g.groupby(["municipality_id", "year", "service"]).agg(**agg).reset_index()
    I["logic_index"] = I["flags_raised"] / I["flags_measured"].where(I["flags_measured"] > 0)

    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for tname in ("ContractFlags", "ContractLogicIndex"):
        cur.execute(f"DELETE FROM RelationsAndConclusions.{tname}")
    load(cur, "RelationsAndConclusions.ContractFlags", F, ["contract_id"] + FLAGS + ["days_to_award", "flags_measured", "flags_raised"])
    load(cur, "RelationsAndConclusions.ContractLogicIndex", I,
         ["municipality_id", "year", "service", "contracts", "value", "flags_measured", "flags_raised", "logic_index",
          "misfiled_entity"] + [f"{k}_share" for k in FLAGS])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()
    rate = F[FLAGS].astype("Float64").mean()
    print(f"  contracts flagged: {len(F):,}; measured share by flag: " +
          ", ".join(f"{k} {F[k].notna().mean():.0%}" for k in FLAGS))
    print("  raised where measured: " + ", ".join(f"{k} {rate[k]:.1%}" for k in FLAGS))
    print(f"  municipality-years in the index: {len(I):,}")


if __name__ == "__main__":
    main()
