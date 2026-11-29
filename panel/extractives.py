"""
Mining and oil: who extracts what, where and since when (decision 41).

    python -m panel.extractives

Sources (datos.gov.co):
- ANM, royalties and volumes extracted (r85m-vv6c): per municipality, project, mineral, quarter and year
  (2004 onwards), royalties paid (pesos) and volume (in the mineral's unit).
- ANM, RUCOM authorised miners - mining title (42ha-fhvj): titles with an authorised operator, with the
  holder's name (decision 42: who exploits the State's subsoil is named), mineral and municipality.
  Partial: the complete list of titles and holders was asked of the ANM by right of petition.
- ANM, National Mining Registry annotations (si2v-pbq5): each act inscribed on an active title (grant,
  cession, extension, seizure, suspension...), with its date. Joined to RUCOM by the file code.
- ANH, monthly production of crude (fdvb-hsrf, barrels) and gas (5dux-bfvx, thousand cubic feet), per
  municipality, field, contract and operating company, 2013 onwards. The crude file writes the municipality
  code wrongly (only its first digits), so crude is placed by department and municipality name.
- ANH, hydrocarbon contracts (2tv8-sxwz): type, signing date, status, stage, basin, contractor(s) with their
  shares, operator.
- MinEnergia, alluvial gold exploitation (EVOA, g48d-yu62): hectares with permits, in transition and
  illicit, per municipality and year (2014-2020, UNODC satellite).

Validation (DataQualityFlags, source 'anm', 'anh', 'minenergia'):
- a code or place that is not a municipality: not loaded, printed;
- negative royalties, volumes or production: error, not loaded.

Loads Territorial_Context.MiningRoyalties, MiningTitleHolders, MiningTitleAnnotations,
HydrocarbonProduction, HydrocarbonContracts and AlluvialGold.
"""
from pathlib import Path

import pandas as pd

from panel import dane, indepaz
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "extractives"
FILES = {"royalties.csv": "r85m-vv6c", "rucom.csv": "42ha-fhvj", "annotations.csv": "si2v-pbq5", "crude.csv": "fdvb-hsrf",
         "gas.csv": "5dux-bfvx", "contracts.csv": "2tv8-sxwz", "evoa.csv": "g48d-yu62"}


def num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "").str.replace(r"^\s*-\s*", "-", regex=True), errors="coerce")


def download():
    from panel.socrata import app_token, query
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, ds in FILES.items():
        if not (CACHE / name).exists():
            query(ds, "*", order=":id", token=app_token()).to_csv(CACHE / name, index=False)
    return {n: pd.read_csv(CACHE / n, dtype=str) for n in FILES}


def by_code(df, col, known, label):
    df = df.copy()
    df["code"] = dane.normalize_code(df[col])
    bad = ~df["code"].isin(known)
    print(f"  {label}: {len(df):,} rows, {bad.sum():,} outside a municipality ({sorted(df.loc[bad, col].dropna().unique())[:6]})")
    df = df[~bad].copy()
    df["municipality_id"] = df["code"].astype(int)
    return df


def by_name(df, dep, mun, label):
    places = df[[dep, mun]].drop_duplicates()
    matched, unmatched = indepaz.match_municipalities(places.rename(columns={dep: "department", mun: "municipality"}).assign(day=None))
    places["code"] = matched["cod_mpio"].values
    df = df.merge(places, on=[dep, mun], how="left")
    print(f"  {label}: {len(df):,} rows, {df['code'].isna().sum():,} not placed ({unmatched['municipality'].head(6).tolist()})")
    df = df.dropna(subset=["code"]).copy()
    df["municipality_id"] = df["code"].astype(int)
    return df


def main():
    f = download()
    known = set(dane.municipalities()["cod_mpio"])

    r = by_code(f["royalties.csv"], "codigo_dane", known, "royalties")
    r = r.assign(year=pd.to_numeric(r["a_o_liquidado"], errors="coerce"),
                 quarter=pd.to_numeric(r["trimestre"].str.extract(r"(\d)", expand=False), errors="coerce"),
                 royalties=num(r["regalias_pagadas"]), volume=num(r["volumenes_de_explotacion"]),
                 resource=r["recurso_natural"].str.strip().str.slice(0, 80), mineral_group=r["min_agrupado2"].str.strip().str.slice(0, 80),
                 project=r["nombre_del_proyecto"].str.strip().str.slice(0, 255), payment=r["contraprestacion"].str.strip().str.slice(0, 60),
                 unit=r["unidad_medida"].str.strip().str.slice(0, 40)).dropna(subset=["year"])
    neg = (r["royalties"] < 0) | (r["volume"] < 0)
    print(f"  royalties: {neg.sum():,} negative rows not loaded")
    r = r[~neg].copy()
    r["id"] = range(1, len(r) + 1)

    h = by_code(f["rucom.csv"], "codigo_dane", known, "RUCOM titles")
    h = h.assign(title_code=h["codigo_expediente"].str.strip().str.slice(0, 40), holder=h["nombre_persona"].str.strip().str.slice(0, 255),
                 mineral=h["mineral"].str.strip().str.slice(0, 255), plant=h["planta_beneficio"].str.strip().str.slice(0, 120))
    h = h.drop_duplicates(["title_code", "holder", "municipality_id", "mineral"])
    h["id"] = range(1, len(h) + 1)

    a = f["annotations.csv"].assign(
        title_code=lambda x: x["codigo_expediente"].str.strip().str.slice(0, 40),
        legal_status=lambda x: x["estado_juridico"].str.strip().str.slice(0, 40),
        modality=lambda x: x["modalidad"].str.strip().str.slice(0, 80),
        annotation=lambda x: x["tipo_de_anotacion"].str.strip().str.slice(0, 120),
        annotated=lambda x: pd.to_datetime(x["fecha_anotacion"], errors="coerce").dt.date,
        executed=lambda x: pd.to_datetime(x["fecha_ejecutoria"], errors="coerce").dt.date)
    a["id"] = range(1, len(a) + 1)
    print(f"  registry annotations: {len(a):,} on {a['title_code'].nunique():,} titles")

    crude = by_name(f["crude.csv"], "departamento", "municipio", "crude")
    crude = crude.assign(product="crude", volume=num(crude["produccion_bls"]), operator=crude["operadora"])
    gas = by_code(f["gas.csv"], "coddanemunicipio", known, "gas")
    gas = gas.assign(product="gas", volume=num(gas["produccionkpc"]), operator=gas["operadora"], mes=gas["mes"])
    p = pd.concat([crude, gas], ignore_index=True)
    p = p.assign(year=pd.to_numeric(p["vigencia"], errors="coerce"), month=pd.to_numeric(p["mes"], errors="coerce"),
                 operator=p["operator"].str.strip().str.slice(0, 160), contract=p["contrato"].str.strip().str.slice(0, 120),
                 contract_type=p["tipo_contrato"].str.strip().str.slice(0, 120), field=p["campo"].str.strip().str.slice(0, 120))
    p = p.dropna(subset=["year", "month", "volume"])
    p = p[p["volume"] >= 0]
    p = p.groupby(["municipality_id", "year", "month", "product", "operator", "contract", "contract_type", "field"],
                  as_index=False)["volume"].sum()

    c = f["contracts.csv"].assign(
        contract=lambda x: x["contrato"].str.strip().str.slice(0, 120), kind=lambda x: x["tipo"].str.strip().str.slice(0, 20),
        signed=lambda x: pd.to_datetime(x["fecha_firma"], errors="coerce").dt.date, status=lambda x: x["estado"].str.strip().str.slice(0, 60),
        stage=lambda x: x["etapa_actual"].str.strip().str.slice(0, 60), surface=lambda x: x["superficie"].str.strip().str.slice(0, 40),
        basin=lambda x: x["cuenca"].str.strip().str.slice(0, 120), contractors=lambda x: x["contratista"].str.strip().str.slice(0, 500),
        operator=lambda x: x["operador"].str.strip().str.slice(0, 160)).drop_duplicates("contract")

    g = by_code(f["evoa.csv"], "codigo_municipio", known, "alluvial gold")
    g = g.assign(year=pd.to_numeric(g["a_o"], errors="coerce"), with_permits=num(g["hectareas_con_permisos"]),
                 in_transition=num(g["hectareas_en_transito_a"]), illicit=num(g["hectareas_explotacion_ilicita"]),
                 total=num(g["total_evidencia_explotacion"])).dropna(subset=["year"])
    g = g.groupby(["municipality_id", "year"], as_index=False)[["with_permits", "in_transition", "illicit", "total"]].sum()

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("MiningRoyalties", "MiningTitleHolders", "MiningTitleAnnotations", "HydrocarbonProduction",
              "HydrocarbonContracts", "AlluvialGold"):
        cur.execute(f"TRUNCATE TABLE Territorial_Context.{t}")
    load(cur, "Territorial_Context.MiningRoyalties", r,
         ["id", "municipality_id", "year", "quarter", "resource", "mineral_group", "project", "payment", "unit", "volume", "royalties"])
    load(cur, "Territorial_Context.MiningTitleHolders", h, ["id", "title_code", "holder", "mineral", "plant", "municipality_id"])
    load(cur, "Territorial_Context.MiningTitleAnnotations", a,
         ["id", "title_code", "legal_status", "modality", "annotation", "annotated", "executed"])
    load(cur, "Territorial_Context.HydrocarbonProduction", p,
         ["municipality_id", "year", "month", "product", "operator", "contract", "contract_type", "field", "volume"])
    load(cur, "Territorial_Context.HydrocarbonContracts", c,
         ["contract", "kind", "signed", "status", "stage", "surface", "basin", "contractors", "operator"])
    load(cur, "Territorial_Context.AlluvialGold", g, ["municipality_id", "year", "with_permits", "in_transition", "illicit", "total"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
