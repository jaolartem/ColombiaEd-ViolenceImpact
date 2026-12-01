"""
Who contracts with the State and who signs for it, from SECOP II contracts (jbjy-vk9h) and the SECOP I rows of
SECOP Integrado (rpmr-utcd, contractors only). A party keeps its id from one run to the next.

A party is one identity, a natural or legal person or a group (consortium, temporary union), identified by its
document; "contractor", "legal representative", "spending officer", "supervisor" and "payment officer" are roles a
party plays, not kinds of party. One person can be a contractor in one year and sign as supervisor in another.

- Territorial_Context.Parties: one row per document, with its most used name and its kind.
- Territorial_Context.PartyNames: every name a document was published under, with how often and when.
- Territorial_Context.PartyRoles: contracts per party, role, contracting entity and year (value for contractors).
- Territorial_Context.LegalRepresentations: who represents which contracting party, and in how many contracts.

Documents: digits only; a NIT loses its check digit (panel.names.nit). The NIT of a natural person is the
cedula plus a check digit, so both reach the same party. Empty, zero, "No definido" and documents shorter than
five digits are not identities and are left out (counted in the report). Natural persons are named in their
public role only (decision 42 and 61); no document is printed in a report.

Run:  python -m panel.parties
"""
import difflib
import glob
import re
import unicodedata

import pandas as pd

from panel.load_db import connect, load
from panel.names import check_digit
from panel.secop_raw import data_root

MAX_VALUE = 1e13
ROLES = {                       # role: (document type column, document column, name column)
    "spending_officer": ("tipo_de_documento_ordenador_del_gasto", "n_mero_de_documento_ordenador_del_gasto",
                         "nombre_ordenador_del_gasto"),
    "supervisor": ("tipo_de_documento_supervisor", "n_mero_de_documento_supervisor", "nombre_supervisor"),
    "payment_officer": ("tipo_de_documento_ordenador_de_pago", "n_mero_de_documento_ordenador_de_pago",
                        "nombre_ordenador_de_pago"),
}
CONTRACTOR = ("tipodocproveedor", "documento_proveedor", "proveedor_adjudicado")
REPRESENTATIVE = ("tipo_de_identificaci_n_representante_legal", "identificaci_n_representante_legal",
                  "nombre_representante_legal")
COLUMNS = (["nit_entidad", "fecha_de_firma", "fecha_de_inicio_del_contrato", "valor_del_contrato", "es_grupo",
            "codigo_proveedor"]
           + list(CONTRACTOR) + list(REPRESENTATIVE) + [c for t in ROLES.values() for c in t])


def plain(s) -> str:
    return " ".join(unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper().split())


PLACEHOLDERS = {"", "NO APLICA", "NO DEFINIDO", "SIN DESCRIPCION", "NA", "N A", "NINGUNO", "NONE", "NAN"}


def name_key(names: pd.Series) -> pd.Series:
    """A name as letters only, for comparing; a placeholder ("No Aplica", "No definido") is no name."""
    k = names.map(plain).str.replace(r"[^A-Z ]", " ", regex=True).str.split().str.join(" ")
    return k.where(~k.isin(PLACEHOLDERS), "")


def same_person(a: str, b: str) -> bool:
    """Two published names for one document are the same party when they are alike (60% or more), or when
    every word of the shorter is in the longer ("JULIAN" and "JULIAN MAURICIO ARANGO TORRES"). An empty name
    is no evidence either way and counts as matching."""
    if not a or not b or a == b:
        return True
    wa, wb = set(a.split()), set(b.split())
    if wa <= wb or wb <= wa:
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


def document(kind: pd.Series, doc: pd.Series) -> pd.Series:
    """Digits of a document; a NIT without its check digit, written after a dash or glued on."""
    raw = doc.astype(str).str.strip()
    nit_type = kind.astype(str).map(plain).str.contains("NIT")
    with_dv = raw.str.contains(r"-\s*\d\s*$")
    digits = raw.str.replace(r"-\s*\d\s*$", "", regex=True).str.replace(r"\D", "", regex=True)
    # a company NIT with its check digit glued on: ten digits, starting 8 or 9, the last one the DIAN digit
    glued = nit_type & ~with_dv & digits.map(
        lambda b: len(b) == 10 and b[0] in "89" and check_digit(b[:9]) == int(b[9]))
    digits = digits.where(~glued, digits.str[:9])
    digits = digits.str.lstrip("0")
    # filler documents: one digit repeated ("111111116", "99999999") or a run ("123456789")
    filler = digits.map(lambda b: len(set(b[:-1])) <= 1 or b in "12345678901234567890"
                        or re.fullmatch(r"\d0{4,}\d?", b) is not None if b else True)
    return digits.where((digits.str.len() >= 5) & ~filler)


def kind_of(doc_type: pd.Series, doc: pd.Series, group: pd.Series) -> pd.Series:
    t = doc_type.astype(str).map(plain)
    legal = t.str.contains("NIT") & doc.str.len().eq(9) & doc.str[0].isin(["8", "9"])
    natural = t.str.contains("CEDULA|CITIZENSHIP|TARJETA|PASAPORTE|PERMISO|REGISTRO CIVIL|EXTRANJER") | \
        (t.str.contains("NIT") & ~legal)
    out = pd.Series("unknown", index=doc.index)
    out[natural] = "natural"
    out[legal] = "legal"
    out[group.astype(str).map(plain).eq("SI")] = "group"
    return out


def read_part(path: str) -> dict:
    d = pd.read_parquet(path, columns=COLUMNS)
    year = pd.to_datetime(d["fecha_de_firma"], errors="coerce").dt.year
    year = year.fillna(pd.to_datetime(d["fecha_de_inicio_del_contrato"], errors="coerce").dt.year)
    d["year"] = year
    d = d[d["year"].between(2000, 2030)].copy()
    d["year"] = d["year"].astype(int)
    d["entity_nit"] = document(pd.Series("NIT", index=d.index), d["nit_entidad"])
    d["value"] = pd.to_numeric(d["valor_del_contrato"], errors="coerce")
    d.loc[(d["value"] < 0) | (d["value"] > MAX_VALUE), "value"] = None

    out = {"names": [], "roles": [], "reps": [], "dropped": {}}
    c_t, c_d, c_n = CONTRACTOR
    d["c_doc"] = document(d[c_t], d[c_d])
    d["c_kind"] = kind_of(d[c_t], d["c_doc"].fillna(""), d["es_grupo"])
    # a group (consortium, temporary union) is known by its SECOP code, which ties it to its members; most groups
    # publish no NIT ("No Definido")
    code = d["codigo_proveedor"].astype(str).str.replace(r"\D", "", regex=True)
    is_group = d["c_kind"].eq("group") & code.str.len().ge(5)
    d["c_doc"] = d["c_doc"].where(~is_group, "G" + code)
    r_t, r_d, r_n = REPRESENTATIVE
    d["r_doc"] = document(d[r_t], d[r_d])

    def add(role, doc, dtype, name, kind, value):
        ok = doc.notna()
        out["dropped"][role] = int((~ok).sum())
        g = pd.DataFrame({"document": doc, "document_type": dtype, "name": name.astype(str).str.strip(),
                          "kind": kind, "role": role, "entity_nit": d["entity_nit"], "year": d["year"],
                          "value": value})[ok]
        out["names"].append(g.groupby(["document", "name"], as_index=False)
                            .agg(uses=("year", "size"), first_year=("year", "min"), last_year=("year", "max")))
        g["nkey"] = name_key(g["name"])
        out["roles"].append(g.groupby(["document", "role", "entity_nit", "year", "nkey"], as_index=False, dropna=False)
                            .agg(contracts=("year", "size"), value=("value", "sum"),
                                 document_type=("document_type", "first"), kind=("kind", "first")))

    add("contractor", d["c_doc"], d[c_t], d[c_n], d["c_kind"], d["value"])
    for role, (t, c, n) in ROLES.items():
        doc = document(d[t], d[c])
        add(role, doc, d[t], d[n], kind_of(d[t], doc.fillna(""), pd.Series("No", index=d.index)),
            pd.Series(float("nan"), index=d.index))
    # the legal representative of a contracting company or group (a natural person contracting is its own)
    rep = d[d["r_doc"].notna() & d["c_doc"].notna() & (d["r_doc"] != d["c_doc"])]
    out["names"].append(pd.DataFrame({"document": rep["r_doc"], "name": rep[r_n].astype(str).str.strip(),
                                      "year": rep["year"]})
                        .groupby(["document", "name"], as_index=False)
                        .agg(uses=("year", "size"), first_year=("year", "min"), last_year=("year", "max")))
    out["reps"].append(rep.groupby(["r_doc", "c_doc"], as_index=False)
                       .agg(contracts=("year", "size"), first_year=("year", "min"), last_year=("year", "max"),
                            document_type=(r_t, "first")))
    return out


def read_part_one(path: str) -> dict:
    """SECOP I contractors (SECOP Integrado, rpmr-utcd, rows of origin SECOPI): the contractor role only; SECOP I
    publishes no spending officer or supervisor."""
    d = pd.read_parquet(path, columns=["origen", "nit_de_la_entidad", "fecha_de_firma_del_contrato", "valor_contrato",
                                       "tipo_documento_proveedor", "documento_proveedor", "nom_raz_social_contratista"])
    d = d[d["origen"].astype(str).str.upper().eq("SECOPI")].copy()
    d["year"] = pd.to_datetime(d["fecha_de_firma_del_contrato"], errors="coerce").dt.year
    d = d[d["year"].between(2000, 2030)].copy()
    d["year"] = d["year"].astype(int)
    doc = document(d["tipo_documento_proveedor"], d["documento_proveedor"])
    value = pd.to_numeric(d["valor_contrato"], errors="coerce")
    value = value.where((value >= 0) & (value <= MAX_VALUE))
    g = pd.DataFrame({"document": doc, "document_type": d["tipo_documento_proveedor"].astype(str),
                      "name": d["nom_raz_social_contratista"].astype(str).str.strip(),
                      "kind": kind_of(d["tipo_documento_proveedor"], doc.fillna(""), pd.Series("No", index=d.index)),
                      "role": "contractor",
                      "entity_nit": document(pd.Series("NIT", index=d.index), d["nit_de_la_entidad"]),
                      "year": d["year"], "value": value})
    dropped = int(g["document"].isna().sum())
    g = g.dropna(subset=["document"])
    g["nkey"] = name_key(g["name"])
    names = g.groupby(["document", "name"], as_index=False).agg(uses=("year", "size"), first_year=("year", "min"),
                                                               last_year=("year", "max"))
    roles = (g.groupby(["document", "role", "entity_nit", "year", "nkey"], as_index=False, dropna=False)
              .agg(contracts=("year", "size"), value=("value", "sum"), document_type=("document_type", "first"),
                   kind=("kind", "first")))
    return {"names": [names], "roles": [roles], "reps": [], "dropped": {"contractor_secop1": dropped}}


def build(dataset: str = "jbjy-vk9h"):
    names, roles, reps, dropped = [], [], [], {}
    jobs = [(dataset, read_part)]
    try:
        raw_parts("rpmr-utcd")
        jobs.append(("rpmr-utcd", read_part_one))
    except SystemExit:
        print("  rpmr-utcd not complete: SECOP I contractors left for the next run")
    for ds, reader in jobs:
        parts = raw_parts(ds)
        for i, p in enumerate(parts, 1):
            o = reader(p)
            names += o["names"]; roles += o["roles"]; reps += o["reps"]
            for k, v in o["dropped"].items():
                dropped[k] = dropped.get(k, 0) + v
            print(f"  {ds}: part {i}/{len(parts)}", flush=True)
    names = (pd.concat(names).groupby(["document", "name"], as_index=False)
               .agg(uses=("uses", "sum"), first_year=("first_year", "min"), last_year=("last_year", "max")))
    roles = (pd.concat(roles).groupby(["document", "role", "entity_nit", "year", "nkey"], as_index=False, dropna=False)
               .agg(contracts=("contracts", "sum"), value=("value", "sum"),
                    document_type=("document_type", "first"), kind=("kind", "first")))
    reps = (pd.concat(reps).groupby(["r_doc", "c_doc"], as_index=False)
              .agg(contracts=("contracts", "sum"), first_year=("first_year", "min"), last_year=("last_year", "max"),
                   document_type=("document_type", "first")))
    print(f"  documents left out (empty, zero, 'No definido', under five digits): {dropped}")
    return names, roles, reps


def parties(names, roles, reps) -> pd.DataFrame:
    """One row per document: its most used name (variants that differ only in case and accents counted
    together), its most common document type, and its kind (a group or a legal person wins over unknown)."""
    n = names.copy()
    n["key"] = n["name"].map(plain)
    best = (n.groupby(["document", "key"], as_index=False)["uses"].sum()
              .sort_values(["document", "uses"], ascending=[True, False]).drop_duplicates("document"))
    shown = (n.merge(best[["document", "key"]], on=["document", "key"])
               .sort_values(["document", "uses"], ascending=[True, False]).drop_duplicates("document")
               [["document", "name"]])
    rank = {"group": 0, "legal": 1, "natural": 2, "unknown": 3}
    k = roles[["document", "kind", "document_type", "contracts"]].copy()
    k["r"] = k["kind"].map(rank)
    kind = k.sort_values(["document", "r"]).drop_duplicates("document")[["document", "kind"]]
    dtype = (k.groupby(["document", "document_type"], as_index=False)["contracts"].sum()
               .sort_values(["document", "contracts"], ascending=[True, False]).drop_duplicates("document")
               [["document", "document_type"]])
    # a document seen only as a legal representative is a natural person, with the type it was published under
    rep_type = (reps.drop_duplicates("r_doc").rename(columns={"r_doc": "document", "document_type": "rep_type"})
                    [["document", "rep_type"]])
    p = (shown.merge(kind, on="document", how="left").merge(dtype, on="document", how="left")
              .merge(rep_type, on="document", how="left"))
    only_rep = p["kind"].isna() & p["rep_type"].notna()
    p.loc[only_rep, "kind"] = "natural"
    p["document_type"] = p["document_type"].fillna(p["rep_type"])
    p = p.drop(columns="rep_type")
    p["kind"] = p["kind"].fillna("unknown")
    p["document_type"] = p["document_type"].astype(str).str.strip().str.slice(0, 40)
    p["name"] = p["name"].astype(str).str.slice(0, 255)
    return p


def groups(p: pd.DataFrame):
    """Members of every group (Grupos de Proveedores, ceth-n4bn), keyed to the group's SECOP code: the party
    rows for groups and members that never contracted in jbjy, and the membership rows."""
    files = raw_parts("ceth-n4bn")
    g = pd.concat([pd.read_parquet(f, columns=["codigo_grupo", "nombre_grupo", "nit_grupo", "nombre_participante",
                                               "nit_participante", "tipo_empresa_participante", "participacion",
                                               "es_lider_del_grupo", "fecha_creaci_n_grupo"]) for f in files])
    g["group_key"] = "G" + g["codigo_grupo"].astype(str).str.replace(r"\D", "", regex=True)
    g["member_key"] = document(pd.Series("NIT", index=g.index), g["nit_participante"])
    g["group_nit"] = document(pd.Series("NIT", index=g.index), g["nit_grupo"])
    g["share"] = pd.to_numeric(g["participacion"], errors="coerce")
    g["is_leader"] = g["es_lider_del_grupo"].astype(str).map(plain).eq("VERDADERO").astype(int)
    known = set(p["document"])
    new_groups = (g[~g["group_key"].isin(known)].drop_duplicates("group_key")
                    [["group_key", "nombre_grupo"]].rename(columns={"group_key": "document", "nombre_grupo": "name"})
                    .assign(kind="group", document_type="SECOP group code"))
    t = g["tipo_empresa_participante"].astype(str).map(plain)
    g["member_kind"] = "unknown"
    g.loc[t.str.contains("PERSONA NATURAL"), "member_kind"] = "natural"
    g.loc[t.str.contains("SOCIEDAD|ENTIDAD|EMPRESA|COOPERATIVA|CORPORACION|FUNDACION|ASOCIACION"), "member_kind"] = "legal"
    m = g.dropna(subset=["member_key"])
    new_members = (m[~m["member_key"].isin(known)].drop_duplicates("member_key")
                     [["member_key", "nombre_participante", "member_kind"]]
                     .rename(columns={"member_key": "document", "nombre_participante": "name", "member_kind": "kind"})
                     .assign(document_type="NIT or cedula (group member)"))
    nits = g.dropna(subset=["group_nit"]).drop_duplicates("group_key").set_index("group_key")["group_nit"]
    links = (m.groupby(["group_key", "member_key"], as_index=False)
              .agg(share=("share", "max"), is_leader=("is_leader", "max")))
    print(f"  groups: {g['group_key'].nunique():,} ({len(new_groups):,} never in a SECOP II contract); "
          f"members: {m['member_key'].nunique():,}; memberships: {len(links):,}; "
          f"rows with no member document: {g['member_key'].isna().sum():,}")
    return pd.concat([new_groups, new_members], ignore_index=True), links, nits


def raw_parts(dataset: str) -> list:
    """The parquet parts of a complete raw dataset, wherever it is: the configured DATA_ROOT (the Drive) or
    the local copy downloads go to while the Drive is busy."""
    import json
    import os
    from pathlib import Path
    # the local copy first when it is complete: reading from it does not depend on the Drive being up
    roots = [Path(os.environ.get("LOCAL_DATA_ROOT", r"E:\Datos\ColombiaEd-ViolenceImpact-local")), data_root()]
    for root in roots:
        folder = root / "secop_raw" / dataset
        state = folder / "state.json"
        if state.is_file() and json.loads(state.read_text()).get("complete"):
            return sorted(glob.glob(str(folder / "part-*.parquet")))
    raise SystemExit(f"{dataset} is not completely downloaded in {roots}")


def main():
    names, roles, reps = build()
    p = parties(names, roles, reps)
    extra, links, group_nits = groups(p)
    p = pd.concat([p, extra], ignore_index=True)
    # internal key -> the two identifiers: a document, or a group's SECOP code (with its NIT when it has one
    # that no other party already uses)
    is_group = p["document"].str.startswith("G")
    p["secop_code"] = p["document"].where(is_group).str[1:]
    nit = p["document"].map(group_nits)
    p["key"] = p["document"]
    p["document"] = p["document"].where(~is_group, nit)
    taken = set(p.loc[~is_group, "document"])
    p.loc[is_group & p["document"].isin(taken), "document"] = None
    # two group codes published with one NIT: the NIT stays with the first; the other keeps only its code
    p.loc[is_group & p["document"].notna() & p.duplicated("document"), "document"] = None
    p["name"] = p["name"].astype(str).str.slice(0, 255)
    p["document_type"] = p["document_type"].astype(str).str.strip().str.slice(0, 40)
    p = p.sort_values("key").reset_index(drop=True)
    db = connect()
    old = pd.read_sql("SELECT id, document, secop_code, document_type, kind, name FROM Territorial_Context.Parties", db)
    db.close()
    old["key"] = old["document"].where(old["secop_code"].isna(), "G" + old["secop_code"].astype(str))
    known = dict(zip(old["key"], old["id"]))
    p["id"] = p["key"].map(known)
    start = int(old["id"].max()) if len(old) else 0
    new = p["id"].isna()
    p.loc[new, "id"] = range(start + 1, start + 1 + int(new.sum()))
    p["id"] = p["id"].astype(int)
    gone = old[~old["key"].isin(set(p["key"]))]
    p = pd.concat([p, gone[["id", "key", "document", "secop_code", "document_type", "kind", "name"]]], ignore_index=True)
    print(f"  ids: {int((~new).sum()):,} kept, {int(new.sum()):,} new, {len(gone):,} kept although not found this run")
    ids = dict(zip(p["key"], p["id"]))
    links["group_id"] = links["group_key"].map(ids)
    links["member_id"] = links["member_key"].map(ids)
    links = links.dropna(subset=["group_id", "member_id"])
    names["party_id"] = names["document"].map(ids)
    names = names.dropna(subset=["party_id"]).reset_index(drop=True)
    names["id"] = names.index + 1
    names["name"] = names["name"].str.slice(0, 255)
    roles["party_id"] = roles["document"].map(ids)
    roles["entity_nit"] = roles["entity_nit"].fillna("")
    # a role published under a name unlike the party's is most likely a mistyped document: it is kept, marked,
    # and left out of the analyses
    canon = dict(zip(p["key"], name_key(p["name"].fillna(""))))
    pairs = roles[["document", "nkey"]].drop_duplicates()
    pairs["name_matches"] = [same_person(canon.get(d, ""), k) for d, k in zip(pairs["document"], pairs["nkey"])]
    roles = roles.merge(pairs, on=["document", "nkey"], how="left")
    roles = (roles.groupby(["party_id", "role", "entity_nit", "year", "name_matches"], as_index=False)
                  .agg(contracts=("contracts", "sum"), value=("value", "sum"), kind=("kind", "first")))
    roles["value"] = roles["value"].where(roles["role"] == "contractor")
    off = roles[~roles["name_matches"]].groupby("role")["contracts"].sum().to_dict()
    print(f"  contracts whose published name does not match the document's party (left out of analyses): {off}")
    reps["representative_id"] = reps["r_doc"].map(ids)
    reps["represented_id"] = reps["c_doc"].map(ids)
    reps = reps.dropna(subset=["representative_id", "represented_id"])

    by_kind = p["kind"].value_counts().to_dict()
    top = roles[(roles["role"] == "contractor") & roles["name_matches"]].groupby("kind")["contracts"].sum().to_dict()
    print(f"  parties: {len(p):,} {by_kind}; contracts by contractor kind: {top}")
    print(f"  names: {len(names):,}; parties with more than one name: "
          f"{(names.groupby('party_id').size() > 1).sum():,}")
    print(f"  roles: {len(roles):,} rows; legal representations: {len(reps):,}")

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("GroupMembers", "LegalRepresentations", "PartyRoles", "PartyNames", "Parties"):
        cur.execute(f"TRUNCATE TABLE Territorial_Context.{t}")
    load(cur, "Territorial_Context.Parties", p, ["id", "document", "secop_code", "document_type", "kind", "name"])
    load(cur, "Territorial_Context.PartyNames", names,
         ["id", "party_id", "name", "uses", "first_year", "last_year"])
    load(cur, "Territorial_Context.PartyRoles", roles,
         ["party_id", "role", "entity_nit", "year", "name_matches", "contracts", "value"])
    load(cur, "Territorial_Context.LegalRepresentations", reps,
         ["representative_id", "represented_id", "contracts", "first_year", "last_year"])
    load(cur, "Territorial_Context.GroupMembers", links, ["group_id", "member_id", "share", "is_leader"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
