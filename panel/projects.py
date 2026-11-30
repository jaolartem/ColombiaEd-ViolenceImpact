"""
From the plan to the contract (decision 91): investment projects (BPIN), year by year, with their funding sources
and their contracts, from the DNP's open data downloaded by panel.secop_raw.

- InvestmentProjects (cf9k-55fw): every project, its sector, total value and the years it was funded.
- InvestmentProjectYears (v4ap-cvae, epzv-8ck4, 7mxf-bp6x): one row per project and year with money in force; the
  executing unit; the objective (the project's general objective, on its first year); progress as of the cut, on its
  last year. Beneficiaries and place are not published by year (iuc2-3r6h gives the project total by place), so
  `beneficiaries` and `geographic_scope` are filled only on the project's last year and say so in the note.
- InvestmentProjectFunding (v4ap-cvae): money in force by project, year and source.
- ProjectContracts (uwns-mbwd): project - contract, with the contract reference as the DNP publishes it.

Amounts are pesos as published. Run:  python -m panel.projects
"""
import pandas as pd

from panel.load_db import connect, load
from panel.parties import raw_parts


def frame(ds: str, cols: list) -> pd.DataFrame:
    import pyarrow.parquet as pq
    return pd.concat([pd.read_parquet(f, columns=[c for c in cols if c in pq.read_schema(f).names]) for f in raw_parts(ds)],
                     ignore_index=True)


def money(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def main():
    basic = frame("cf9k-55fw", ["bpin", "nombreproyecto", "objetivogeneral", "sector", "entidadresponsable",
                                "valortotalproyecto", "totalbeneficiario"]).drop_duplicates("bpin")
    fin = frame("v4ap-cvae", ["bpin", "vigencia", "fuentedefinanciaci_n", "valorvigente", "valorobligado"])
    fin["year"] = pd.to_numeric(fin["vigencia"], errors="coerce")
    fin["amount"] = money(fin["valorvigente"])
    fin = fin.dropna(subset=["bpin", "year"])
    fin["year"] = fin["year"].astype(int)
    fin["source"] = fin["fuentedefinanciaci_n"].fillna("not stated").astype(str).str.strip().str.slice(0, 160)
    executing = frame("epzv-8ck4", ["bpin", "entidadejecutora"]).drop_duplicates("bpin").set_index("bpin")["entidadejecutora"]
    progress = frame("7mxf-bp6x", ["bpin", "avancefisico", "avancefinanciero"]).drop_duplicates("bpin").set_index("bpin")
    places = frame("iuc2-3r6h", ["bpin", "departamento", "municipio", "totalbeneficiario"])
    places["beneficiaries"] = pd.to_numeric(places["totalbeneficiario"], errors="coerce")
    where = places.groupby("bpin").agg(
        beneficiaries=("beneficiaries", "sum"),
        scope=("municipio", lambda s: "; ".join(sorted(set(map(str, s.dropna())))[:40])))

    span = fin.groupby("bpin")["year"].agg(["min", "max"])
    top_source = fin.groupby(["bpin", "source"])["amount"].sum().reset_index().sort_values("amount").drop_duplicates("bpin", keep="last").set_index("bpin")["source"]
    P = pd.DataFrame({"bpin": basic["bpin"].astype(str).str.strip().str.slice(0, 20),
                      "name": basic["nombreproyecto"].astype(str).str.slice(0, 1000),
                      "entity_nit": None,
                      "sector": basic["sector"].astype(str).str.slice(0, 160),
                      "value": money(basic["valortotalproyecto"])})
    P["source"] = P["bpin"].map(top_source).str.slice(0, 160)
    P["first_year"] = P["bpin"].map(span["min"]).astype("Int64")
    P["last_year"] = P["bpin"].map(span["max"]).astype("Int64")
    P["objective_id"] = None
    P = P.drop_duplicates("bpin")

    Y = fin.groupby(["bpin", "year"], as_index=False)["amount"].sum()
    Y = Y[Y["bpin"].isin(P["bpin"])]
    Y["executing_unit"] = Y["bpin"].map(executing).astype("string").str.slice(0, 255)
    first = Y.groupby("bpin")["year"].transform("min") == Y["year"]
    last = Y.groupby("bpin")["year"].transform("max") == Y["year"]
    goal = basic.set_index("bpin")["objetivogeneral"]
    Y["objectives"] = Y["bpin"].map(goal).where(first)
    Y["beneficiaries"] = Y["bpin"].map(where["beneficiaries"]).where(last).round().astype("Int64")
    Y["beneficiaries_note"] = pd.Series("project total by place (iuc2-3r6h), not by year", index=Y.index).where(last & Y["beneficiaries"].notna())
    Y["geographic_scope"] = Y["bpin"].map(where["scope"]).where(last).astype("string").str.slice(0, 255)
    Y["results"] = None
    Y["progress_and_limits"] = (("physical progress " + Y["bpin"].map(progress["avancefisico"]).astype(str) +
                                 "%, financial progress " + Y["bpin"].map(progress["avancefinanciero"]).astype(str) + "%, as of the cut")
                                .where(last & Y["bpin"].isin(progress.index)))
    Y["source_url"] = "https://www.datos.gov.co/d/v4ap-cvae"

    F = fin[fin["bpin"].isin(P["bpin"])].groupby(["bpin", "year", "source"], as_index=False)["amount"].sum()

    pc = frame("uwns-mbwd", ["bpin", "referenciacontrato"]).dropna()
    C = pd.DataFrame({"bpin": pc["bpin"].astype(str).str.strip().str.slice(0, 20),
                      "contract_id": pc["referenciacontrato"].astype(str).str.strip().str.slice(0, 60),
                      "source": "DNP-ProyectosContratos"})
    C = C[C["bpin"].isin(P["bpin"]) & C["contract_id"].ne("")].drop_duplicates(["bpin", "contract_id"])

    db = connect()
    cur = db.cursor()
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    for t in ("ProjectContracts", "InvestmentProjectFunding", "InvestmentProjectYears", "InvestmentProjects"):
        cur.execute(f"DELETE FROM State_Action.{t}")
    load(cur, "State_Action.InvestmentProjects", P, ["bpin", "name", "entity_nit", "sector", "source", "value", "first_year",
                                                     "last_year", "objective_id"])
    load(cur, "State_Action.InvestmentProjectYears", Y, ["bpin", "year", "executing_unit", "amount", "beneficiaries",
                                                         "beneficiaries_note", "geographic_scope", "objectives", "results",
                                                         "progress_and_limits", "source_url"])
    load(cur, "State_Action.InvestmentProjectFunding", F, ["bpin", "year", "source", "amount"])
    load(cur, "State_Action.ProjectContracts", C, ["bpin", "contract_id", "source"])
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    db.commit()
    db.close()
    print(f"  projects: {len(P):,}; project-years: {len(Y):,}; funding rows: {len(F):,}; project-contract links: {len(C):,}")


if __name__ == "__main__":
    main()
