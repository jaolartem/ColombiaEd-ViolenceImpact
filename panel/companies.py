"""
Companies: the commercial register (RUES, Confecamaras) and the largest firms (Supersociedades), by NIT.

    python -m panel.companies              # legal persons and non-profit entities
    python -m panel.companies --contractors  # plus the natural persons who are contractors (needs panel.secop)

Sources (datos.gov.co):
- Confecamaras, "Personas Naturales, Personas Juridicas y Entidades Sin Animo de Lucro" (c82u-588k):
  every registration of the 57 chambers of commerce, 9.5 million rows: name, NIT, legal form, economic
  activity (CIIU), registration, renewal and cancellation dates, status, chamber and legal representative.
  The register gives the chamber, not the municipality.
- Supersociedades, "10.000 Empresas mas Grandes del Pais" (6cat-2gcs): the 10,000 largest firms each year
  with domicile, CIIU, revenue, profit, assets, liabilities and equity.

Who is kept (decision 42): every legal person and non-profit entity, with its legal representative (who
acts for a company that may contract with the State). Of the 7 million natural persons registered as
merchants, only those who contracted a school service (SECOP) are kept, with --contractors.

The NIT is kept without its check digit, as in panel.secop, so a company is the same in SECOP, the register
and Supersociedades.

Validation (printed): registrations without a NIT are kept by chamber and registration number; a NIT with
more than one registration keeps all of them (a company may register branches in several chambers).

Loads Territorial_Context.Companies and CompanyFinancials.
"""
import argparse
from pathlib import Path

import pandas as pd

from panel.load_db import connect, load
from panel.secop import nit

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "companies"
FIELDS = ("codigo_camara, camara_comercio, matricula, razon_social, sigla, nit, numero_identificacion, clase_identificacion, "
          "cod_ciiu_act_econ_pri, cod_ciiu_act_econ_sec, fecha_matricula, fecha_renovacion, ultimo_ano_renovado, "
          "fecha_cancelacion, tipo_sociedad, organizacion_juridica, categoria_matricula, estado_matricula, "
          "num_identificacion_representante_legal, representante_legal")


def register(where, name):
    from panel.socrata import app_token, query
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{name}.csv"
    if not path.exists():
        query("c82u-588k", FIELDS, where=where, order=":id", token=app_token(), retries=5).to_csv(path, index=False)
    return pd.read_csv(path, dtype=str)


def contractors():
    """Natural persons registered as merchants whose document is a school-service contractor's."""
    db = connect()
    cur = db.cursor()
    cur.execute("SELECT DISTINCT contractor_document FROM Territorial_Context.SchoolServiceContracts "
                "WHERE contractor_document IS NOT NULL AND contractor_document_type NOT LIKE '%NIT%'")
    docs = sorted(r[0] for r in cur.fetchall())
    db.close()
    frames = []
    for i in range(0, len(docs), 300):
        part = ",".join(f"'{d}'" for d in docs[i:i + 300] if d.isdigit())
        frames.append(register(f"organizacion_juridica = 'PERSONA NATURAL' AND numero_identificacion in ({part})", f"natural_{i:06d}"))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def tidy(d):
    d = d.copy()
    d["nit"] = nit(d["nit"].fillna(d["numero_identificacion"]))
    for c in ("fecha_matricula", "fecha_renovacion", "fecha_cancelacion"):
        d[c] = pd.to_datetime(d[c], format="%Y%m%d", errors="coerce").dt.date.where(
            pd.to_datetime(d[c], format="%Y%m%d", errors="coerce").notna(),
            pd.to_datetime(d[c], errors="coerce").dt.date)
    out = pd.DataFrame({
        "chamber_code": d["codigo_camara"].str.strip().str.slice(0, 10),
        "chamber": d["camara_comercio"].str.strip().str.slice(0, 120),
        "registration": d["matricula"].str.strip().str.slice(0, 30),
        "nit": d["nit"],
        "name": d["razon_social"].str.strip().str.slice(0, 255),
        "legal_form": d["organizacion_juridica"].str.strip().str.slice(0, 120),
        "ciiu": d["cod_ciiu_act_econ_pri"].str.strip().str.slice(0, 10),
        "ciiu_secondary": d["cod_ciiu_act_econ_sec"].str.strip().str.slice(0, 10),
        "registered": d["fecha_matricula"], "renewed": d["fecha_renovacion"], "cancelled": d["fecha_cancelacion"],
        "last_year_renewed": pd.to_numeric(d["ultimo_ano_renovado"], errors="coerce").astype("Int64"),
        "status": d["estado_matricula"].str.strip().str.slice(0, 80),
        "legal_representative": d["representante_legal"].str.strip().str.slice(0, 255),
        "legal_representative_document": d["num_identificacion_representante_legal"].str.replace(r"\D", "", regex=True).str.slice(0, 30),
    })
    return out.drop_duplicates(["chamber_code", "registration"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contractors", action="store_true")
    a = parser.parse_args()
    legal = register("organizacion_juridica != 'PERSONA NATURAL' OR organizacion_juridica IS NULL", "legal_persons")
    print(f"  register: {len(legal):,} legal persons and non-profit entities", flush=True)
    frames = [legal]
    if a.contractors:
        n = contractors()
        print(f"  register: {len(n):,} natural persons who are school-service contractors")
        frames.append(n)
    c = tidy(pd.concat(frames, ignore_index=True))
    c["id"] = range(1, len(c) + 1)
    print(f"  {c['nit'].isna().sum():,} registrations without a NIT; {c['nit'].duplicated(keep=False).sum():,} share a NIT")

    from panel.socrata import app_token, query
    path = CACHE / "largest.csv"
    if not path.exists():
        query("6cat-2gcs", "*", order=":id", token=app_token()).to_csv(path, index=False)
    s = pd.read_csv(path, dtype=str)
    num = lambda x: pd.to_numeric(x.astype(str).str.replace(r"[$,\s]", "", regex=True), errors="coerce")
    fin = pd.DataFrame({
        "nit": nit(s["nit"]), "year": pd.to_numeric(s["a_o_de_corte"], errors="coerce").astype("Int64"),
        "name": s["raz_n_social"].str.strip().str.slice(0, 255), "supervisor": s["supervisor"].str.slice(0, 80),
        "department": s["departamento_domicilio"].str.slice(0, 80), "city": s["ciudad_domicilio"].str.slice(0, 80),
        "ciiu": s["ciiu"].str.slice(0, 10), "macrosector": s["macrosector"].str.slice(0, 80),
        "revenue": num(s["ingresos_operacionales"]), "profit": num(s["ganancia_p_rdida"]), "assets": num(s["total_activos"]),
        "liabilities": num(s["total_pasivos"]), "equity": num(s["total_patrimonio"]),
    }).dropna(subset=["nit", "year"]).drop_duplicates(["nit", "year"])
    print(f"  largest firms: {len(fin):,} firm-years, {fin['year'].min()}-{fin['year'].max()}")

    db = connect()
    cur = db.cursor()
    for t in ("Companies", "CompanyFinancials"):
        cur.execute(f"TRUNCATE TABLE Territorial_Context.{t}")
    load(cur, "Territorial_Context.Companies", c,
         ["id", "chamber_code", "chamber", "registration", "nit", "name", "legal_form", "ciiu", "ciiu_secondary", "registered",
          "renewed", "cancelled", "last_year_renewed", "status", "legal_representative", "legal_representative_document"])
    load(cur, "Territorial_Context.CompanyFinancials", fin,
         ["nit", "year", "name", "supervisor", "department", "city", "ciiu", "macrosector", "revenue", "profit", "assets",
          "liabilities", "equity"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
