"""
The neighbourhood around each school: who arrived there between 2013 and 2018, by the 2018 census (decision 107).

    python -m panel.school_neighbourhood

Sources, both under the source data folder (panel.paths.source_data):
- MEN_sedes_2019/MEN_sedes_educativas_x5ay-984n.csv: the Ministry of Education's school sites, 2019 (datos.gov.co
  x5ay-984n; DUE and SIMAT, coordinates from DANE). Its open coordinates are rounded to two decimals, about
  1.1 km, so a site cannot be placed in its own urban sector (median 0.15 km2).
- Censo2018_MGN/MGN_NivelSectorUrbano_Integrado_CNPV.zip: the census urban sectors (DANE MGN 2018).

What is measured is the school's surroundings: the urban sectors of the same municipality whose centroid lies
within RADIUS of the site's point (the rounding moves a point at most about 0.8 km), with the census counts of
people aged 5-19 and of those who lived five years before in another municipality or abroad
(Structural_Violence.CensusMigration2018). Rural sites and sites without coordinates get no ring.

Loads Education_Outcomes.SchoolSiteSurroundings, one row per school site.
"""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from panel.load_db import connect, load
from panel.paths import source_data

DATA = source_data()
SITES = DATA / "MEN_sedes_2019" / "MEN_sedes_educativas_x5ay-984n.csv"
SECTORS = ("zip://" + str(DATA / "Censo2018_MGN" / "MGN_NivelSectorUrbano_Integrado_CNPV.zip")
           + "!MGN_NivelSectorUrbano_Integrado_CNPV/MGN_ANM_SECTOR_URBANO.shp")
RADIUS = 1500                                   # metres
CRS = 9377                                      # MAGNA-SIRGAS / Origen-Nacional, metres
COLUMNS = ["site_code", "school_id", "municipality_id", "zone", "sector", "lon", "lat", "enrolment_2019",
           "nearest_urban_sector", "ring_sectors", "ring_persons_5_19", "ring_moved_municipality", "ring_moved_abroad"]


def main():
    s = pd.read_csv(SITES, dtype=str)
    s = pd.DataFrame({"site_code": pd.to_numeric(s["codigo_dane_sede"], errors="coerce"),
                      "school_id": pd.to_numeric(s["codigo_dane"], errors="coerce"),
                      "municipality_id": pd.to_numeric(s["cod_dane_municipio"], errors="coerce"),
                      "zone": s["zona"].str.lower().map({"urbana": "urban", "rural": "rural"}),
                      "sector": s["cte_id_sector"].map({"OFICIAL": "official", "NO OFICIAL": "private"}),
                      "lon": pd.to_numeric(s["coordenada_x_sede"], errors="coerce"),
                      "lat": pd.to_numeric(s["coordenada_y_sede"], errors="coerce"),
                      "enrolment_2019": pd.to_numeric(s["total_matricula"], errors="coerce")})
    s = s.dropna(subset=["site_code"]).drop_duplicates("site_code")
    ok = s["lon"].between(-82, -66) & s["lat"].between(-4.5, 13.5)
    s.loc[~ok, ["lon", "lat"]] = np.nan

    sec = gpd.read_file(SECTORS, columns=["DPTO_CCDGO", "MPIO_CCDGO", "SETU_CCDGO"], engine="pyogrio").to_crs(CRS)
    sec["municipality_id"] = sec["DPTO_CCDGO"].astype(int) * 1000 + sec["MPIO_CCDGO"].astype(int)
    sec["urban_sector"] = sec["SETU_CCDGO"].str.strip()
    c = sec.geometry.centroid
    sec["x"], sec["y"] = c.x, c.y

    db = connect()
    cur = db.cursor()
    cur.execute("""SELECT municipality_id, urban_sector, SUM(persons), SUM(moved_5y_municipality), SUM(moved_5y_abroad)
                   FROM Structural_Violence.CensusMigration2018 WHERE area = 'urban' AND age_group BETWEEN 2 AND 4
                   GROUP BY 1, 2""")
    cm = pd.DataFrame(cur.fetchall(), columns=["municipality_id", "urban_sector", "persons", "moved_municipality", "moved_abroad"])
    for col in ["persons", "moved_municipality", "moved_abroad"]:
        cm[col] = pd.to_numeric(cm[col]).astype(float)
    sec = sec.merge(cm, on=["municipality_id", "urban_sector"], how="left").fillna({"persons": 0, "moved_municipality": 0, "moved_abroad": 0})

    pts = gpd.GeoSeries(gpd.points_from_xy(s["lon"], s["lat"]), crs=4326).to_crs(CRS)
    s["px"], s["py"] = pts.x.values, pts.y.values
    out = []
    for m, g in s[(s["zone"] == "urban") & s["lon"].notna()].groupby("municipality_id"):
        sm = sec[sec["municipality_id"] == m]
        if sm.empty:
            continue
        tree = cKDTree(sm[["x", "y"]].values)
        xy = g[["px", "py"]].values
        _, nearest = tree.query(xy)
        rings = tree.query_ball_point(xy, RADIUS)
        for (_, r), n, ring in zip(g.iterrows(), nearest, rings):
            ring = ring or [n]
            rs = sm.iloc[ring]
            out.append({"site_code": r["site_code"], "nearest_urban_sector": sm.iloc[n]["urban_sector"], "ring_sectors": len(ring),
                        "ring_persons_5_19": rs["persons"].sum(), "ring_moved_municipality": rs["moved_municipality"].sum(),
                        "ring_moved_abroad": rs["moved_abroad"].sum()})
    s = s.merge(pd.DataFrame(out), on="site_code", how="left")
    cur.execute("TRUNCATE TABLE Education_Outcomes.SchoolSiteSurroundings")
    load(cur, "Education_Outcomes.SchoolSiteSurroundings", s, COLUMNS)
    db.commit()
    u = s[s["zone"] == "urban"]
    print(f"  sites {len(s):,}; urban {len(u):,}, with a ring {u['ring_sectors'].notna().sum():,}; "
          f"median sectors in a ring {u['ring_sectors'].median():.0f}; children 5-19 in a ring, median {u['ring_persons_5_19'].median():,.0f}")


if __name__ == "__main__":
    main()
