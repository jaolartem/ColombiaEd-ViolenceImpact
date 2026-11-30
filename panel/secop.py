"""
Public contracting, first round (decision 43): every municipality's contracting summarised, and in detail
the contracts of the services that reach schools.

    python -m panel.secop          # download (cached per year in cache/secop), validate and load

Source: Colombia Compra Eficiente, "SECOP Integrado" (datos.gov.co rpmr-utcd): every contract of SECOP I
(2004 onwards) and SECOP II (2015 onwards), 23 million rows, with the contracting entity (NIT, level,
department and municipality as names), modality, type, signing date, value and contractor (document
and name). Coverage grows until 2012; from then on every territorial entity reports.

1. ContractingSummary: per entity, year, modality and type of contract, the contracts and their value.
   The modality is kept literally and grouped in ContractModalities (direct award, special regime,
   minimum amount, abbreviated selection, public tender, merit contest, other), because SECOP I and II
   and the successive laws write it in 31 ways.
2. SchoolServiceContracts: each contract whose object names a school service (school feeding and PAE,
   school transport, educational institutions and their sites, educational infrastructure), with its
   contractor named (decision 42). The service is read from the object by the rules in SERVICES, in
   order: feeding, transport, buildings (works on an educational site), other.

The entity's municipality is matched to DANE by department and name (panel.indepaz.match_municipalities);
national entities and entities whose place is "No Definido" have none.

Validation (DataQualityFlags, source 'secop'):
- SECOP Integrado repeats some SECOP I contracts thousands of times: contracts are counted and valued once
  each, and an entity-year filed as more than twice as many rows as contracts is annotated (inconsistent);
- a negative value, a value above 10 trillion pesos for any contract or above 2 trillion for one school
  service contract: value not loaded (the source has typing errors), the school contracts annotated (error);
- an entity's place that does not match a municipality: counted and printed.

Loads Territorial_Context.ContractModalities, ContractingEntities, ContractingSummary and
SchoolServiceContracts. The second round (every contract of the case municipalities) comes after the
typology and the twins.
"""
import re
import unicodedata
from pathlib import Path

import pandas as pd

from panel import indepaz
from panel.load_db import connect, load
from panel.socrata import app_token, query

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "secop"
DATASET = "rpmr-utcd"
YEARS = range(2004, 2027)
KEYWORDS = ["ALIMENTACION ESCOLAR", "ALIMENTACIÓN ESCOLAR", "RESTAURANTE ESCOLAR", "RESTAURANTES ESCOLARES",
            "COMPLEMENTO ALIMENTARIO", "TRANSPORTE ESCOLAR", "INSTITUCION EDUCATIVA", "INSTITUCIÓN EDUCATIVA",
            "INSTITUCIONES EDUCATIVAS", "SEDE EDUCATIVA", "SEDES EDUCATIVAS", "ESTABLECIMIENTO EDUCATIVO",
            "ESTABLECIMIENTOS EDUCATIVOS", "INFRAESTRUCTURA EDUCATIVA"]
SERVICES = [
    ("school_feeding", r"ALIMENTACION ESCOLAR|RESTAURANTES? ESCOLAR|COMPLEMENTOS? ALIMENTARIO|\bPAE\b"),
    ("school_transport", r"TRANSPORTE ESCOLAR"),
    ("school_buildings", r"CONSTRUCCION|MEJORAMIENTO|ADECUACION|MANTENIMIENTO|REPARACION|AMPLIACION|OBRA|"
                         r"INFRAESTRUCTURA|INTERVENTORIA|DOTACION|MOBILIARIO"),
]
MODALITIES = [
    ("direct_award", r"DIRECTA"),
    ("special_regime", r"REGIMEN ESPECIAL"),
    ("minimum_amount", r"MINIMA CUANTIA"),
    ("abbreviated_selection", r"SELECCION ABREVIADA|SUBASTA|ACUERDO MARCO"),
    ("public_tender", r"LICITACION"),
    ("merit_contest", r"CONCURSO DE MERITOS"),
]
# SECOP place names -> DANE names, both normalised with indepaz.key; each one checked against the DANE list
DEPARTMENTS = {"san andres providencia y santa catalina": "archipielago de san andres providencia y santa catalina",
               "distrito capital de bogota": "bogota d c"}
PLACES = {
    ("archipielago de san andres providencia y santa catalina", "san andres"): "san andres",
    ("bogota d c", "bogota"): "bogota d c", ("bogota d c", "distrito capital"): "bogota d c",
    ("antioquia", "el retiro"): "retiro", ("antioquia", "el penol"): "penol", ("antioquia", "san andres"): "san andres de cuerquia",
    ("antioquia", "carolina del principe"): "carolina",
    ("putumayo", "san miguel de mocoa"): "mocoa", ("putumayo", "villa garzon villa amazonica"): "villagarzon",
    ("putumayo", "valle del guamuez la hormiga"): "valle del guamuez", ("putumayo", "san miguel la dorada"): "san miguel",
    ("magdalena", "ariguani el dificil"): "ariguani", ("sucre", "since"): "san luis de since",
    ("tolima", "el espinal"): "espinal", ("tolima", "el libano"): "libano", ("tolima", "el guamo"): "guamo",
    ("tolima", "san sebastian de mariquita"): "mariquita", ("tolima", "guayabal"): "armero",
    ("cauca", "paez belalcazar"): "paez", ("cauca", "sotara"): "sotara paispamba", ("cauca", "lopez"): "lopez de micay",
    ("cordoba", "purisima"): "purisima de la concepcion", ("bolivar", "san estanislao de kostka"): "san estanislao",
    ("bolivar", "santa rosa de lima"): "santa rosa", ("huila", "el pital"): "pital", ("boyaca", "guican"): "guican de la sierra",
    ("boyaca", "chiquiza san pedro de iguaque"): "chiquiza", ("norte de santander", "santodomigo de silos"): "silos",
    ("norte de santander", "la playa de belen"): "la playa", ("norte de santander", "salazar de las palmas"): "salazar",
    ("choco", "bajo baudo pizarro"): "bajo baudo", ("choco", "medio san juan andagoya"): "medio san juan",
    ("choco", "belen de bajira"): "nuevo belen de bajira", ("narino", "roberto payan san jose"): "roberto payan",
    ("narino", "cuaspud"): "cuaspud carlosama", ("cesar", "manaure"): "manaure balcon del cesar",
    ("amazonas", "el encanto"): "el encanto anm", ("amazonas", "la chorrera"): "la chorrera anm",
    ("amazonas", "tarapaca"): "tarapaca anm", ("amazonas", "la pedrera"): "la pedrera anm",
    ("amazonas", "miriti parana"): "miriti parana anm",
}
MAX_VALUE = 2e12            # one school-service contract: 2 trillion pesos (2 billones)
MAX_CONTRACT = 1e13         # any contract: 10 trillion pesos
# one row per contract: SECOP Integrado repeats some SECOP I contracts thousands of times (one 2019 contract of
# Medellin 204,736 times), so contracts are counted and valued once each
CONTRACTS = ("origen, nivel_entidad, nit_de_la_entidad, nombre_de_la_entidad, departamento_entidad, municipio_entidad, "
             "modalidad_de_contrataci_n, tipo_de_contrato, numero_del_contrato")
DETAIL = ("origen, nivel_entidad, nit_de_la_entidad, nombre_de_la_entidad, departamento_entidad, municipio_entidad, "
          "numero_del_contrato, numero_de_proceso, modalidad_de_contrataci_n, tipo_de_contrato, fecha_de_firma_del_contrato, "
          "valor_contrato, tipo_documento_proveedor, documento_proveedor, nom_raz_social_contratista, objeto_del_proceso, url_contrato")


def plain(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()


def yearly(name, select, where, group, token):
    """One query per year, cached; a year too heavy for one request is asked month by month."""
    CACHE.mkdir(parents=True, exist_ok=True)
    frames = []
    for y in YEARS:
        path = CACHE / f"{name}_{y}.csv"
        if not path.exists():
            w = f"date_extract_y(fecha_de_firma_del_contrato) = {y}" + (f" AND ({where})" if where else "")
            try:
                df = query(DATASET, select, where=w, group=group, token=token, retries=2)
            except Exception:
                parts = [query(DATASET, select, where=f"{w} AND date_extract_m(fecha_de_firma_del_contrato) = {m}",
                               group=group, token=token, retries=4) for m in range(1, 13)]
                df = pd.concat([p for p in parts if len(p)], ignore_index=True)
                if group:
                    df["contracts"] = pd.to_numeric(df["contracts"], errors="coerce")
                    df["value"] = pd.to_numeric(df["value"], errors="coerce")
                    df = df.groupby([c.strip() for c in group.split(",")], as_index=False, dropna=False).agg(
                        contracts=("contracts", "sum"), value=("value", "max"))
            df.to_csv(path, index=False)
        df = pd.read_csv(path, dtype=str)
        print(f"  {name} {y}: {len(df):,} rows", flush=True)
        frames.append(df.assign(year=y))
    return pd.concat(frames, ignore_index=True)


def modality(text):
    p = plain(text)
    return next((code for code, rx in MODALITIES if re.search(rx, p)), "other")


def service(text):
    p = plain(text)
    return next((code for code, rx in SERVICES if re.search(rx, p)), "other_education")


def nit(s: pd.Series) -> pd.Series:
    """The NIT without its check digit ("890905211-1", "8909052111" and "890905211" are Medellin); not a NIT:
    none. The rule lives in panel.names."""
    from panel.names import nit as normalised
    return normalised(s)


NAME_COLS = ["nit_de_la_entidad", "nombre_de_la_entidad", "nivel_entidad", "departamento_entidad", "municipio_entidad"]


def attribute(*frames):
    """Each row's entity is the NIT of the contracting unit its published name belongs to
    (Territorial_Context.ContractingUnitNames, built by panel.names), not the NIT it was filed under: SECOP I
    filed some mayoralties under a neighbour's NIT, and some names were filed under no NIT at all. Before the
    names are built (first run), the published NIT stands."""
    db = connect()
    names = pd.read_sql("SELECT n.published_nit, n.name, n.level, n.department, n.municipality, u.entity_nit "
                        "FROM Territorial_Context.ContractingUnitNames n "
                        "JOIN Territorial_Context.ContractingUnits u ON u.id = n.unit_id", db)
    db.close()
    if names.empty:
        print("  no contracting units yet (run python -m panel.names entities): entities by published NIT")
        return
    names.columns = NAME_COLS + ["entity_nit"]
    names[NAME_COLS] = names[NAME_COLS].fillna("")
    names = names.drop_duplicates(NAME_COLS)
    for f in frames:
        keys = f[NAME_COLS].fillna("")
        unit_nit = keys.merge(names, on=NAME_COLS, how="left")["entity_nit"].values
        moved = pd.notna(unit_nit) & (unit_nit != f["nit_de_la_entidad"].fillna("").values)
        print(f"  {moved.sum():,} rows attributed to another NIT than the one published "
              f"({f['nit_de_la_entidad'].isna().values[moved].sum():,} of them published with none)")
        f["nit_de_la_entidad"] = pd.Series(unit_nit, index=f.index).fillna(f["nit_de_la_entidad"])


# municipalities named after people, whose names also name schools and units ("ESCUELA DE POLICIA SIMON BOLIVAR"):
# a place only after "MUNICIPIO DE"
HEROES = {"BOLIVAR", "SUCRE", "SANTANDER", "NARINO", "CALDAS", "CORDOBA", "RICAURTE", "URIBE", "MOSQUERA",
          "GIRARDOT", "ANZOATEGUI", "TORRES", "OBANDO", "HERRAN", "ARBOLEDA", "SALGAR", "CAICEDO", "PAEZ"}


def place_by_department(rows: pd.DataFrame) -> dict:
    """NIT -> municipality, for entities whose rows name a department but no municipality ("No Definido"): the
    Distrito Capital is Bogota; otherwise a name that names exactly one municipality of that department, with the
    department's own name taken out first ("CONCEJO MUNICIPAL DE FUSAGASUGA", "POLICIA METROPOLITANA DE POPAYAN";
    never "DEPARTAMENTO DE POLICIA SUCRE" -> Sucre). Anything else stays unplaced."""
    db = connect()
    mun = pd.read_sql("SELECT m.id, m.name, d.name AS dname FROM RelationsAndConclusions.Municipalities m "
                      "JOIN RelationsAndConclusions.Departments d ON d.id = m.department_id", db)
    db.close()
    words = lambda s: " ".join(re.sub(r"\(.*?\)|[^A-Z0-9 ]", " ", plain(s)).split())
    mun["dk"] = mun["dname"].map(indepaz.key).replace(DEPARTMENTS)
    mun["w"] = mun["name"].map(words)
    out = {}
    for nit_value, g in rows.groupby("nit_de_la_entidad"):
        dks = set(g["departamento_entidad"].dropna().map(indepaz.key).replace(DEPARTMENTS)) - {"no definido"}
        if any("bogota" in d for d in dks):
            out[nit_value] = 11001
            continue
        if len(dks) != 1:
            continue
        dk = dks.pop()
        cand = mun[(mun["dk"] == dk) & (mun["w"].str.len() >= 4)]
        dname = words(cand["dname"].iloc[0]) if len(cand) else ""
        hits = set()
        for name in g["nombre_de_la_entidad"].dropna():
            text = " " + (words(name).replace(dname, " ") if dname else words(name)) + " "
            hits |= {r.id for r in cand.itertuples() if f" {r.w} " in text
                     and (r.w not in HEROES or f" MUNICIPIO DE {r.w} " in text)}
        if len(hits) == 1:
            out[nit_value] = hits.pop()
    return out


def entities(*frames):
    """One row per NIT, with the name and place under which most of its rows were filed (a NIT is sometimes
    filed under another entity's name)."""
    cols = ["nit_de_la_entidad", "nombre_de_la_entidad", "nivel_entidad", "departamento_entidad", "municipio_entidad"]
    rows = pd.concat([f[cols] for f in frames]).dropna(subset=["nit_de_la_entidad"])
    rows = rows.groupby(cols, dropna=False).size().rename("n").reset_index().sort_values("n", ascending=False)
    e = rows.drop_duplicates("nit_de_la_entidad")
    places = rows[["departamento_entidad", "municipio_entidad"]].drop_duplicates()
    dk = places["departamento_entidad"].map(indepaz.key).replace(DEPARTMENTS)
    mk = [PLACES.get((d, indepaz.key(m)), indepaz.key(m)) for d, m in zip(dk, places["municipio_entidad"])]
    matched, unmatched = indepaz.match_municipalities(pd.DataFrame({"department": dk.values, "municipality": mk, "day": None}))
    places["cod_mpio"] = matched["cod_mpio"].values
    # the municipality with most rows among those that name one: SECOP II often files "No Definido", and the
    # most-filed name alone left Bogota's own NIT with no municipality
    rows = rows.merge(places, on=["departamento_entidad", "municipio_entidad"], how="left")
    rows["municipality_id"] = pd.to_numeric(rows["cod_mpio"], errors="coerce").astype("Int64")
    home = (rows.dropna(subset=["municipality_id"]).groupby(["nit_de_la_entidad", "municipality_id"])["n"].sum()
                .reset_index().sort_values("n", ascending=False).drop_duplicates("nit_de_la_entidad"))
    e = e.merge(home[["nit_de_la_entidad", "municipality_id"]], on="nit_de_la_entidad", how="left")
    loose = e["municipality_id"].isna()
    if loose.any():
        found = place_by_department(rows[rows["nit_de_la_entidad"].isin(e.loc[loose, "nit_de_la_entidad"])])
        e.loc[loose, "municipality_id"] = e.loc[loose, "nit_de_la_entidad"].map(found).astype("Int64")
        print(f"  {e.loc[loose, 'municipality_id'].notna().sum():,} entities with no municipality in any row placed "
              f"by their department (Bogota) or the one municipality of it their names name")
    print(f"  entities: {len(e):,}; {e['municipality_id'].isna().sum():,} without a municipality "
          f"({len(unmatched):,} places unmatched, e.g. {unmatched['municipality'].head(6).tolist()})")
    e["level"] = e["nivel_entidad"].map(plain).str.strip().replace({"": None})
    return e.rename(columns={"nit_de_la_entidad": "nit", "nombre_de_la_entidad": "name"})[["nit", "name", "level", "municipality_id"]]


def main():
    token = app_token()
    s = yearly("contracts", CONTRACTS + ", count(*) as contracts, max(valor_contrato) as value", None, CONTRACTS, token)
    s["rows"] = pd.to_numeric(s["contracts"], errors="coerce")
    s["contracts"] = 1
    where = " OR ".join(f"upper(objeto_del_proceso) like '%{k}%'" for k in KEYWORDS)
    # school services: every SECOP Integrado row the measured classifier marks (panel.school_services, decision 76),
    # once the full download is there; until then, the fixed phrases of the summary query
    from panel import school_services
    d = school_services.integrado()
    if d is None:
        d = yearly("school_services", DETAIL, where, None, token)

    for f in (s, d):
        f["nit_de_la_entidad"] = nit(f["nit_de_la_entidad"])
    attribute(s, d)
    print(f"  {s['nit_de_la_entidad'].isna().sum():,} contracts with no NIT and no unit: not loaded")
    ent = entities(s, d)
    for f in (s, d):
        f["modalidad_de_contrataci_n"] = f["modalidad_de_contrataci_n"].fillna("No definido")
    mods = pd.DataFrame({"literal": pd.concat([s["modalidad_de_contrataci_n"], d["modalidad_de_contrataci_n"]]).dropna().unique()})
    mods["literal"] = mods["literal"].str.strip().str.slice(0, 160)
    mods = mods.drop_duplicates("literal").reset_index(drop=True)
    mods["id"] = range(1, len(mods) + 1)
    mods["kind"] = mods["literal"].map(modality)
    mod_id = dict(zip(mods["literal"], mods["id"]))

    s["modality_id"] = s["modalidad_de_contrataci_n"].str.strip().str.slice(0, 160).map(mod_id)
    s["contract_type"] = s["tipo_de_contrato"].fillna("No definido").str.strip().str.slice(0, 80)
    s["value"] = pd.to_numeric(s["value"], errors="coerce")
    s = s.dropna(subset=["nit_de_la_entidad"])
    s.loc[(s["value"] < 0) | (s["value"] > MAX_CONTRACT), "value"] = None      # typing errors in the trillions
    s["repeated"] = s["rows"] > 1
    s = s.groupby(["nit_de_la_entidad", "year", "origen", "modality_id", "contract_type"], as_index=False, dropna=False).agg(
        contracts=("contracts", "sum"), value=("value", "sum"), repeated=("repeated", "sum"), rows=("rows", "sum"))
    s = s.rename(columns={"nit_de_la_entidad": "entity_nit", "origen": "system"})
    rep = s.groupby(["entity_nit", "year"], as_index=False)[["contracts", "repeated", "rows"]].sum()
    rep = rep.merge(ent[["nit", "municipality_id"]], left_on="entity_nit", right_on="nit").dropna(subset=["municipality_id"])
    rep = rep[rep["rows"] > 2 * rep["contracts"]]
    rep_flags = pd.DataFrame({"source": "secop", "source_table": "ContractingSummary", "column_name": "contracts",
                              "municipality_id": rep["municipality_id"].astype(int).values, "period": rep["year"].astype(str).values,
                              "kind": "inconsistent", "value": rep["rows"].values,
                              "note": ("entity " + rep["entity_nit"] + ": " + rep["contracts"].astype(int).astype(str)
                                       + " contracts filed as more rows (value); counted once each").values})

    d["value"] = pd.to_numeric(d["valor_contrato"], errors="coerce")
    d["entity_nit"] = d["nit_de_la_entidad"]
    d = d.merge(ent[["nit", "municipality_id"]], left_on="entity_nit", right_on="nit", how="left")
    bad = (d["value"] < 0) | (d["value"] > MAX_VALUE)
    f = d[bad & d["municipality_id"].notna()]
    flags = pd.DataFrame({"source": "secop", "source_table": "SchoolServiceContracts", "column_name": "value",
                          "municipality_id": f["municipality_id"].astype(int).values, "period": f["year"].astype(str).values,
                          "kind": "error", "value": f["value"].values,
                          "note": "negative or above 2 trillion pesos for one school contract; value not loaded"})
    flags = pd.concat([flags, rep_flags], ignore_index=True)
    d.loc[bad, "value"] = None
    if "service" not in d.columns:
        d["service"] = d["objeto_del_proceso"].map(service)
    d["modality_id"] = d["modalidad_de_contrataci_n"].str.strip().str.slice(0, 160).map(mod_id)
    d["signed"] = pd.to_datetime(d["fecha_de_firma_del_contrato"], errors="coerce").dt.date
    d["contract_number"] = d["numero_del_contrato"].fillna(d["numero_de_proceso"]).astype(str).str.slice(0, 120)
    d["process_number"] = d["numero_de_proceso"].astype(str).str.slice(0, 120)
    d["contractor_document_type"] = d["tipo_documento_proveedor"].str.strip().str.slice(0, 60)
    d["contractor_document"] = d["documento_proveedor"].astype(str).str.replace(r"\D", "", regex=True).replace({"": None}).str.slice(0, 30)
    d["contractor_name"] = d["nom_raz_social_contratista"].str.strip().str.slice(0, 255)
    d["object"] = d["objeto_del_proceso"].str.strip().str.slice(0, 1000)
    d["url"] = d["url_contrato"].astype(str).str.extract(r"(https?://[^\s'\"]+)", expand=False).str.slice(0, 500)
    d["system"] = d["origen"]
    d = d.drop_duplicates(["entity_nit", "system", "contract_number", "process_number", "contractor_document", "signed"])
    d = d.reset_index(drop=True)
    d["id"] = d.index + 1
    by_service = d.groupby("service")["value"].agg(["size", "sum"])
    print(by_service.assign(sum=lambda x: (x["sum"] / 1e12).round(2)).rename(columns={"sum": "trillion"}).to_string())
    print(f"  secop error {len(flags):,}")

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute("DELETE FROM RelationsAndConclusions.DataQualityFlags WHERE source = 'secop'")
    if len(flags):
        load(cur, "RelationsAndConclusions.DataQualityFlags", flags,
             ["source", "source_table", "column_name", "municipality_id", "period", "kind", "value", "note"])
    for t in ("SchoolServiceContracts", "ContractingSummary", "ContractingEntities", "ContractModalities"):
        cur.execute(f"TRUNCATE TABLE Territorial_Context.{t}")
    load(cur, "Territorial_Context.ContractModalities", mods, ["id", "literal", "kind"])
    load(cur, "Territorial_Context.ContractingEntities", ent, ["nit", "name", "level", "municipality_id"])
    load(cur, "Territorial_Context.ContractingSummary", s,
         ["entity_nit", "year", "system", "modality_id", "contract_type", "contracts", "value"])
    load(cur, "Territorial_Context.SchoolServiceContracts", d,
         ["id", "entity_nit", "system", "contract_number", "process_number", "modality_id", "signed", "value", "service",
          "contractor_document_type", "contractor_document", "contractor_name", "object", "url"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
