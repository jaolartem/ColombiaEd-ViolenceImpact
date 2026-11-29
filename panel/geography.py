"""
Municipal boundaries: who borders whom, and how large each municipality is.

    python -m panel.geography

Source: IGAC municipal boundaries (the official limits, "Municipio" layer), served by the Agencia Nacional
de Hidrocarburos' geographic service:
https://geovisor.anh.gov.co/server/rest/services/GEOVISOR_v32/ANH_ENTIDADES_TERRIT/FeatureServer/1
(copyright IGAC). DANE's own download portal (geoportal.dane.gov.co) did not answer from here.

The polygons are kept in cache/geography/municipalities.geojson, outside the database. Into the database
go the area in hectares (the denominator for land shares) and the pairs of municipalities that share a
border (the spatial weights of the spatial analysis).

Validation (printed): a polygon whose code is not a municipality; a municipality without a polygon; a
municipality without neighbours (islands: San Andres, Providencia).

Loads RelationsAndConclusions.MunicipalAreas and MunicipalNeighbours.
"""
import json
from pathlib import Path

import pandas as pd
import requests

from panel import dane
from panel.load_db import connect, load

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "geography"
LAYER = "https://geovisor.anh.gov.co/server/rest/services/GEOVISOR_v32/ANH_ENTIDADES_TERRIT/FeatureServer/1/query"


def download():
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / "municipalities.geojson"
    if not path.exists():
        features, offset = [], 0
        while True:
            r = requests.get(LAYER, params={"where": "1=1", "outFields": "CODIGO,COD_MUNICI,COD_DEPART,NOMBRE_ENT,DEPARTAMEN,AREA_HA",
                                            "outSR": 4326, "f": "geojson", "resultOffset": offset, "resultRecordCount": 100},
                             timeout=300)
            r.raise_for_status()
            page = r.json().get("features", [])
            if not page:
                break
            features += page
            offset += len(page)
            print(f"  {offset:,} polygons", flush=True)
        path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path


def main():
    import geopandas as gpd
    g = gpd.read_file(download())
    known = set(dane.municipalities()["cod_mpio"])
    code = g["CODIGO"].astype(str).str.strip()
    code = code.where(code.str.fullmatch(r"\d{5}"), g["COD_DEPART"].astype(str).str.zfill(2) + g["COD_MUNICI"].astype(str).str.zfill(3))
    g["code"] = dane.normalize_code(code)
    bad = ~g["code"].isin(known)
    print(f"  {len(g):,} polygons; {bad.sum():,} not a municipality ({g.loc[bad, 'NOMBRE_ENT'].head(6).tolist()})")
    g = g[~bad].dissolve(by="code", aggfunc={"AREA_HA": "sum"}).reset_index()
    print(f"  {len(known - set(g['code'])):,} municipalities without a polygon: {sorted(known - set(g['code']))[:10]}")
    g["municipality_id"] = g["code"].astype(int)
    m = g.to_crs(9377)                                   # MAGNA-SIRGAS origen nacional, metres
    areas = pd.DataFrame({"municipality_id": m["municipality_id"], "area_ha": (m.geometry.area / 1e4).round(1),
                          "area_ha_igac": pd.to_numeric(m["AREA_HA"], errors="coerce").round(1)})
    near = gpd.sjoin(m[["municipality_id", "geometry"]], m[["municipality_id", "geometry"]].assign(geometry=m.geometry.buffer(50)),
                     predicate="intersects", lsuffix="a", rsuffix="b")
    pairs = near[near["municipality_id_a"] != near["municipality_id_b"]][["municipality_id_a", "municipality_id_b"]]
    pairs = pairs.drop_duplicates().rename(columns={"municipality_id_a": "municipality_id", "municipality_id_b": "neighbour_id"})
    lonely = set(m["municipality_id"]) - set(pairs["municipality_id"])
    print(f"  {len(pairs):,} neighbour pairs; without neighbours: {sorted(lonely)}")
    db = connect()
    cur = db.cursor()
    for t in ("MunicipalNeighbours", "MunicipalAreas"):
        cur.execute(f"TRUNCATE TABLE RelationsAndConclusions.{t}")
    load(cur, "RelationsAndConclusions.MunicipalAreas", areas, ["municipality_id", "area_ha", "area_ha_igac"])
    load(cur, "RelationsAndConclusions.MunicipalNeighbours", pairs, ["municipality_id", "neighbour_id"])
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
