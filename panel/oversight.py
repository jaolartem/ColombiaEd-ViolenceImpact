"""
Interventoria (decision 51): which contract each oversight contract watches, and who oversees whom.

1. Oversight contracts in SECOP II (jbjy-vk9h) and in the SECOP I rows of SECOP Integrado (rpmr-utcd; ids
   "SECOPI:<contract number>"): type "Interventoria", or an object that opens with
   "INTERVENTORIA" (after "CONTRATAR" / "CONTRATACION DE"). A person hired to work inside an interventoria
   ("COMO AUXILIAR AMBIENTAL DE LA INTERVENTORIA") is not one.
2. Each is linked to the contract it watches, among the same entity's works and consultancy contracts:
   - "reference": the object cites the watched contract's number with its year ("CONTRATO DE OBRA NO. 1196 DE
     2019") or its reference ("LP-122-2021"), and exactly one candidate carries it;
   - "text": otherwise, the candidate whose object is most alike (TF-IDF cosine over the object with the
     interventoria boilerplate removed), signed from 18 months before to 4 months after, with a score of 0.35
     or more and clear of the runner-up by 0.05.
3. Reciprocal oversight: party X oversees a contract of party Y, and Y oversees one of X's, directly or through
   a group (consortium, temporary union) either belongs to.

Tables: RelationsAndConclusions.OversightLinks, RelationsAndConclusions.ReciprocalOversight.
Run:  python -m panel.oversight
"""
import re

import numpy as np
import pandas as pd

from panel.load_db import connect, load
from panel.parties import CONTRACTOR, document, kind_of, plain, raw_parts

COLUMNS = ["id_contrato", "proceso_de_compra", "referencia_del_contrato", "nit_entidad", "tipo_de_contrato",
           "descripcion_del_proceso", "objeto_del_contrato", "fecha_de_firma", "valor_del_contrato", "es_grupo",
           "codigo_proveedor"] + list(CONTRACTOR)
OPENS = r"^(?:CONTRATA(?:R|CION DE)(?: LA| UNA| EL)?\s+)?L?INTERVENTORIA"
STAFF = r"\bCOMO (?:PROFESIONAL|AUXILIAR|APOYO|INGENIER|RESIDENTE|TECNICO|ABOGAD|ARQUITECT|CONTADOR|INSPECTOR|" \
        r"ESPECIALISTA|COORDINADOR|DIRECTOR)|^PRESTA"
WATCHED_TYPES = r"OBRA|CONSULTORIA|CONCESION|ASOCIACION PUBLICO"
BOILERPLATE = r"\bL?INTERVENTORIA\b|TECNICA|ADMINISTRATIVA|FINANCIERA|AMBIENTAL|JURIDICA|LEGAL|CONTABLE|SOCIAL|" \
              r"INTEGRAL|OPERATIVA|AL CONTRATO|CUYO OBJETO|ES|EL|LA|LOS|LAS|DE|DEL|PARA|Y|EN|CON|POR|QUE|UN|UNA"


def contracts() -> pd.DataFrame:
    keep = []
    for i, f in enumerate(raw_parts("jbjy-vk9h"), 1):
        d = pd.read_parquet(f, columns=COLUMNS)
        d["text"] = (d["descripcion_del_proceso"].fillna("") + " " + d["objeto_del_contrato"].fillna("")).map(plain)
        d["type"] = d["tipo_de_contrato"].map(plain)
        d["oversight"] = (d["type"].str.contains("INTERVENTORIA")
                          | d["text"].str.contains(OPENS)) & ~d["text"].str.contains(STAFF)
        d["watchable"] = d["type"].str.contains(WATCHED_TYPES) & ~d["oversight"]
        d = d[d["oversight"] | d["watchable"]].copy()
        c_t, c_d, _ = CONTRACTOR
        doc = document(d[c_t], d[c_d])
        group = kind_of(d[c_t], doc.fillna(""), d["es_grupo"]).eq("group")
        code = d["codigo_proveedor"].astype(str).str.replace(r"\D", "", regex=True)
        d["party_key"] = doc.where(~(group & code.str.len().ge(5)), "G" + code)
        d["entity_nit"] = document(pd.Series("NIT", index=d.index), d["nit_entidad"])
        d["signed"] = pd.to_datetime(d["fecha_de_firma"], errors="coerce")
        d["value"] = pd.to_numeric(d["valor_del_contrato"], errors="coerce")
        keep.append(d[["id_contrato", "referencia_del_contrato", "entity_nit", "type", "text", "signed", "value",
                       "party_key", "oversight"]])
        print(f"  part {i}: {d['oversight'].sum():,} oversight, {(~d['oversight']).sum():,} watchable", flush=True)
    try:
        one = raw_parts("rpmr-utcd")
    except SystemExit:
        one = []
        print("  rpmr-utcd not complete: SECOP I oversight left for the next run")
    for i, f in enumerate(one, 1):
        d = pd.read_parquet(f)
        d = d[d["origen"].astype(str).str.upper().eq("SECOPI")].copy()
        d["text"] = (d["objeto_a_contratar"].fillna("") + " " + d["objeto_del_proceso"].fillna("")).map(plain)
        d["type"] = d["tipo_de_contrato"].map(plain)
        d["oversight"] = (d["type"].str.contains("INTERVENTORIA") | d["text"].str.contains(OPENS)) & ~d["text"].str.contains(STAFF)
        d["watchable"] = d["type"].str.contains(WATCHED_TYPES) & ~d["oversight"]
        d = d[d["oversight"] | d["watchable"]].copy()
        d["id_contrato"] = ("SECOPI:" + d["numero_del_contrato"].astype(str)).str.slice(0, 40)
        d["referencia_del_contrato"] = d["numero_de_proceso"].astype(str)
        d["party_key"] = document(d["tipo_documento_proveedor"], d["documento_proveedor"])
        d["entity_nit"] = document(pd.Series("NIT", index=d.index), d["nit_de_la_entidad"])
        d["signed"] = pd.to_datetime(d["fecha_de_firma_del_contrato"], errors="coerce")
        d["value"] = pd.to_numeric(d["valor_contrato"], errors="coerce")
        keep.append(d[["id_contrato", "referencia_del_contrato", "entity_nit", "type", "text", "signed", "value",
                       "party_key", "oversight"]])
        print(f"  SECOP I part {i}: {d['oversight'].sum():,} oversight", flush=True)
    c = pd.concat(keep, ignore_index=True)
    return c.drop_duplicates("id_contrato", keep="last")


def cited(text: str) -> set:
    """Contract numbers an object cites: "NO. 1196 DE 2019" -> {"1196-2019"}; references like "LP-122-2021"."""
    out = {f"{int(n)}-{y}" for n, y in re.findall(r"(?:NO|NUMERO|N)\.?\s*(\d{1,6})\s*(?:DE|-|/)\s*(20\d\d)", text)}
    out |= {re.sub(r"[^A-Z0-9]", "", r) for r in re.findall(r"\b[A-Z]{2,6}[- ]?\d{1,5}[- ]20\d\d\b", text)}
    return out


def reference_keys(ref: str) -> set:
    ref = plain(ref)
    out = {re.sub(r"[^A-Z0-9]", "", ref)}
    m = re.search(r"(\d{1,6})\D+(20\d\d)", ref)
    if m:
        out.add(f"{int(m.group(1))}-{m.group(2)}")
    return out - {""}


def link(c: pd.DataFrame) -> pd.DataFrame:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import linear_kernel
    links = []
    for nit_value, g in c.groupby("entity_nit"):
        ov, wt = g[g["oversight"]], g[~g["oversight"]]
        if ov.empty or wt.empty:
            continue
        keys = {}
        for r in wt.itertuples(index=False):
            for k in reference_keys(str(r.referencia_del_contrato)):
                keys.setdefault(k, set()).add(r.id_contrato)
        done = set()
        for r in ov.itertuples(index=False):
            hits = set().union(*[keys.get(k, set()) for k in cited(r.text)]) if cited(r.text) else set()
            if len(hits) == 1:
                links.append((r.id_contrato, hits.pop(), nit_value, "reference", 1.0))
                done.add(r.id_contrato)
        rest = ov[~ov["id_contrato"].isin(done)]
        if rest.empty:
            continue
        strip = lambda s: re.sub(rf"\b(?:{BOILERPLATE})\b", " ", s)
        vec = TfidfVectorizer(min_df=1, ngram_range=(1, 2), sublinear_tf=True)
        m = vec.fit_transform(pd.concat([rest["text"], wt["text"]]).map(strip))
        sim = linear_kernel(m[:len(rest)], m[len(rest):])
        w_signed = wt["signed"].values
        for i, r in enumerate(rest.itertuples(index=False)):
            s = sim[i].copy()
            if pd.notna(r.signed):
                days = (r.signed - pd.to_datetime(w_signed)).days
                s[~((days >= -120) & (days <= 540))] = 0
            order = np.argsort(s)[::-1]
            best, second = s[order[0]], (s[order[1]] if len(order) > 1 else 0)
            if best >= 0.35 and best - second >= 0.05:
                links.append((r.id_contrato, wt["id_contrato"].iloc[order[0]], nit_value, "text", round(float(best), 3)))
    return pd.DataFrame(links, columns=["oversight_contract", "watched_contract", "entity_nit", "method", "score"])


def reciprocal(c: pd.DataFrame, links: pd.DataFrame) -> pd.DataFrame:
    """Pairs of parties that oversee each other, directly or through a group they belong to."""
    db = connect()
    parties = pd.read_sql("SELECT id, document, secop_code FROM Territorial_Context.Parties", db)
    members = pd.read_sql("SELECT group_id, member_id FROM Territorial_Context.GroupMembers", db)
    db.close()
    key_to_id = {**dict(zip(parties["document"].dropna(), parties.loc[parties["document"].notna(), "id"])),
                 **{"G" + s: i for s, i in zip(parties["secop_code"].dropna(), parties.loc[parties["secop_code"].notna(), "id"])}}
    party = c.set_index("id_contrato")["party_key"].map(key_to_id)
    e = links.assign(overseer=links["oversight_contract"].map(party), watched=links["watched_contract"].map(party))
    e = e.dropna(subset=["overseer", "watched"]).astype({"overseer": int, "watched": int})
    # each party stands for itself and for every group it belongs to
    expand = pd.concat([pd.DataFrame({"party": parties["id"], "actor": parties["id"]}),
                        members.rename(columns={"group_id": "party", "member_id": "actor"})])
    a = (e.merge(expand.rename(columns={"party": "overseer", "actor": "x"}), on="overseer")
          .merge(expand.rename(columns={"party": "watched", "actor": "y"}), on="watched"))
    a = a[a["x"] != a["y"]]
    a["via"] = np.where((a["x"] == a["overseer"]) & (a["y"] == a["watched"]), "direct", "group")
    d = a.groupby(["x", "y"]).agg(contracts=("oversight_contract", "nunique"), via=("via", "min")).reset_index()
    back = d.rename(columns={"x": "y", "y": "x", "contracts": "back", "via": "via_back"})
    r = d.merge(back, on=["x", "y"])
    r = r[r["x"] < r["y"]]
    r["via"] = np.where((r["via"] == "direct") & (r["via_back"] == "direct"), "direct", "group")
    return r.rename(columns={"x": "party_a", "y": "party_b", "contracts": "a_over_b", "back": "b_over_a"})[
        ["party_a", "party_b", "a_over_b", "b_over_a", "via"]]


def main():
    c = contracts()
    print(f"  oversight contracts: {c['oversight'].sum():,}; watchable contracts: {(~c['oversight']).sum():,}")
    links = link(c)
    n_ov = c["oversight"].sum()
    print(f"  linked: {len(links):,} of {n_ov:,} ({len(links) / max(n_ov, 1):.0%}); "
          f"{links['method'].value_counts().to_dict()}")
    rec = reciprocal(c, links)
    print(f"  reciprocal pairs: {len(rec):,} {rec['via'].value_counts().to_dict()}")
    db = connect()
    cur = db.cursor()
    for t in ("OversightLinks", "ReciprocalOversight"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.OversightLinks", links,
         ["oversight_contract", "watched_contract", "entity_nit", "method", "score"])
    load(cur, "RelationsAndConclusions.ReciprocalOversight", rec, ["party_a", "party_b", "a_over_b", "b_over_a", "via"])
    db.commit()
    db.close()
    c[c["oversight"]].assign(linked=lambda x: x["id_contrato"].isin(links["oversight_contract"])) \
        [["id_contrato", "entity_nit", "type", "signed", "value", "linked"]].to_parquet(
        "cache/oversight_contracts.parquet", index=False)
    c[["id_contrato", "referencia_del_contrato", "entity_nit", "type", "text", "signed"]].to_parquet(
        "cache/oversight_candidates.parquet", index=False)


if __name__ == "__main__":
    main()
