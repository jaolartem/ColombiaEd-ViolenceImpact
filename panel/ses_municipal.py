"""
The socioeconomic index of Saber 11 households by municipality and year, adjusted to DANE and DNP figures with a
small-area model (Fay-Herriot).

    python -m panel.ses_municipal

What is combined and why it can be combined:

1. Students' index: output/saber11/ses/index/<period>.parquet (panel.ses_index), joined to
   Education_Outcomes.Students by id = ESTU_CONSECUTIVO and period (inside the files the second semester of 2019-2022
   is 20194 ... 20224, as in panel.saber11_inventory). The municipality is where the student lives
   (residence_municipality_id) and, when that is not recorded (all of 1996-2005), where the school is
   (municipality_id). Both are DANE DIVIPOLA codes, the same code DANE and DNP use, which is what allows the join.
2. Direct estimate per municipality and year (both semesters together): mean of the index, with variance
   var(index)/n + mean(se^2)/n, the second term being the index's own measurement error.
3. Covariates, the same municipality code:
   - DANE census 2018 (structural_violence.Census2018Municipal): multidimensional poverty (ipm), share of dwellings
     in strata 1-2, with internet, with earth floor, with sewer. One value per municipality, used for every year.
   - DNP TerriData (territorial_context.MunicipalIndicators), the value of that same year: tax revenue per person
     (070010020, log), fixed internet penetration (030010003), net enrolment in upper secondary (040010010),
     water coverage (030010005). A covariate enters a year only if 95% of municipalities have it that year;
     the few missing are filled with that year's median.
4. Model, per year: Fay-Herriot area-level model (R package sae, eblupFH, REML). The adjusted value pulls each
   municipality's direct mean toward what the covariates predict, more strongly the fewer students it has.
   Municipalities with no students that year get the covariate prediction (synthetic estimate).

Writes output/saber11/ses/municipal_ses.csv (municipality, year, n, direct, direct_var, adjusted, mse, synthetic)
and output/saber11/ses/municipal_fit.csv (per year: covariates used, coefficients, variance of the area effect).
"""
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from panel.load_db import connect

OUT = Path("output/saber11/ses")
DNP = {"070010020": "log_tax_pc", "030010003": "internet_pen", "040010010": "net_enrol_upper", "030010005": "water_cov"}
CENSUS = ["ipm", "share_stratum_1_2", "share_internet", "share_earth_floor", "share_sewer"]


def file_period(p: int):
    return p - 2 if p % 10 == 4 else p


def students(db):
    s = pd.read_sql("SELECT id, exam_period_id p, COALESCE(residence_municipality_id, municipality_id) muni "
                    "FROM Education_Outcomes.Students", db)
    s["PERIODO"] = s["p"].map(file_period)
    return s.drop(columns="p")


def direct(db):
    s = students(db)
    parts = []
    for f in sorted((OUT / "index").glob("*.parquet")):
        x = pd.read_parquet(f).dropna(subset=["ses"])
        x["id"] = x["ESTU_CONSECUTIVO"].astype(str)
        x = x.merge(s[s["PERIODO"] == x["PERIODO"].iloc[0]][["id", "muni"]], on="id", how="inner")
        parts.append(x[["muni", "PERIODO", "ses", "ses_se"]])
    x = pd.concat(parts)
    x["year"] = x["PERIODO"] // 10
    x["se2"] = x["ses_se"] ** 2
    g = x.groupby(["muni", "year"]).agg(n=("ses", "size"), direct=("ses", "mean"), var=("ses", "var"),
                                         se2=("se2", "mean")).reset_index()
    g["direct_var"] = (g["var"].fillna(g["var"].median()) + g["se2"]) / g["n"]
    return g.drop(columns=["var", "se2"])


def covariates(db, years):
    census = pd.read_sql(f"SELECT municipality_id muni, {', '.join(CENSUS)} "
                         "FROM structural_violence.Census2018Municipal", db)
    codes = ", ".join(f"'{c}'" for c in DNP)
    dnp = pd.read_sql(f"SELECT municipality_id muni, year, indicator_code code, AVG(value) value "
                      f"FROM territorial_context.MunicipalIndicators WHERE indicator_code IN ({codes}) "
                      f"GROUP BY 1, 2, 3", db)
    dnp["code"] = dnp["code"].map(DNP)
    dnp = dnp.pivot_table(index=["muni", "year"], columns="code", values="value").reset_index()
    dnp["log_tax_pc"] = np.log(dnp["log_tax_pc"].clip(lower=1))
    rows = []
    for y in years:
        c = census.copy()
        c["year"] = y
        c = c.merge(dnp[dnp["year"] == y], on=["muni", "year"], how="left")
        rows.append(c)
    return pd.concat(rows, ignore_index=True)


def main():
    db = connect()
    d = direct(db)
    cov = covariates(db, sorted(d["year"].unique()))
    db.close()
    data = cov.merge(d, on=["muni", "year"], how="left")
    data.to_csv(OUT / "municipal_input.csv", index=False)
    subprocess.run(["Rscript", "panel/ses_fayherriot.R", str(OUT), ",".join(CENSUS + list(DNP.values()))],
                   check=True)


if __name__ == "__main__":
    main()
