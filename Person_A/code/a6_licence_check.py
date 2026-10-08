"""
a6_licence_check.py - PERSON A, OPTIONAL data-quality check (recommended)

OpenStreetMap is mapped by volunteers, so some restaurants are missing. This
script MEASURES how complete it is by comparing it with an independent,
official list: the City of Calgary business licences (Open Calgary Socrata
API, dataset vdjc-pybd), filtered to food-service / restaurant licence types.

Matching rule: a licence and an OSM place are the same restaurant if they are
within 50 m of each other AND their names are similar (rapidfuzz token-set
ratio >= 85 after removing words like "restaurant", "ltd", "inc").

Outputs: data/interim/licences_food.csv, data/interim/licence_osm_matches.csv
         + coverage figures in data/logs/acquisition_log.jsonl
Run:  python a6_licence_check.py     (after a1)
Licence: Open Government Licence - City of Calgary. Only business trade names
         are kept; owner names are never stored.
"""

import geopandas as gpd
import pandas as pd
from rapidfuzz import fuzz

from common import INTERIM, PROJECTED, RAW, TODAY, WGS84, get_session, log_step, normalize_name, save_json

ENDPOINT = "https://data.calgary.ca/resource/vdjc-pybd.json"
WHERE = ("homeoccind = 'N' AND (upper(licencetypes) like '%FOOD SERVICE%' "
         "OR upper(licencetypes) like '%RESTAURANT%')")
MATCH_DISTANCE_M, MATCH_MIN_SCORE, PAGE = 50, 85, 5000


def restaurant_like(types: str) -> bool:
    t = (types or "").upper()
    return "(SEATING)" in t or "(NO SEATING)" in t or "RESTAURANT" in t


def fetch_licences() -> pd.DataFrame:
    s, rows, offset = get_session(), [], 0
    while True:
        r = s.get(ENDPOINT, params={"$where": WHERE, "$limit": PAGE, "$offset": offset,
                                    "$order": "getbusid"}, timeout=90)
        r.raise_for_status()
        page = r.json()
        rows += page
        if len(page) < PAGE:
            break
        offset += PAGE
    save_json(rows, RAW / "licences" / f"licences_food_raw_{TODAY}.json")
    out = []
    for rec in rows:
        lon, lat = ((rec.get("point") or {}).get("coordinates") or [None, None])
        types = " ".join((rec.get("licencetypes") or "").replace(",", ";").split())
        out.append({"licence_id": str(rec.get("getbusid")), "tradename": rec.get("tradename"),
                    "licence_types": types, "restaurant_like": restaurant_like(types),
                    "lat": lat, "lon": lon})
    return pd.DataFrame(out).dropna(subset=["lat", "lon"]).drop_duplicates("licence_id")


def main():
    lic = fetch_licences()
    lic.to_csv(INTERIM / "licences_food.csv", index=False)
    osm = pd.read_csv(INTERIM / "osm_restaurants.csv")

    to_gdf = lambda d: gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.lon, d.lat), crs=WGS84).to_crs(PROJECTED)
    go, gl = to_gdf(osm), to_gdf(lic)
    zones = go[["restaurant_id", "name", "geometry"]].copy()
    zones["geometry"] = zones.buffer(MATCH_DISTANCE_M)
    pairs = gpd.sjoin(zones, gl[["licence_id", "tradename", "geometry"]], predicate="contains")
    pairs["distance_m"] = [round(go.geometry.loc[i].distance(gl.geometry.loc[j]), 1)
                           for i, j in zip(pairs.index, pairs["index_right"])]
    pairs["name_score"] = [fuzz.token_set_ratio(normalize_name(a), normalize_name(b))
                           if normalize_name(a) and normalize_name(b) else 0
                           for a, b in zip(pairs["name"], pairs["tradename"])]
    best = (pairs.sort_values(["name_score", "distance_m"], ascending=[False, True])
                 .drop_duplicates("restaurant_id"))
    best = best[best["name_score"] >= MATCH_MIN_SCORE]
    best[["restaurant_id", "name", "licence_id", "tradename", "distance_m", "name_score"]] \
        .to_csv(INTERIM / "licence_osm_matches.csv", index=False)

    rl = lic[lic["restaurant_like"]]
    found = rl["licence_id"].isin(best["licence_id"]).mean()
    matched = osm["restaurant_id"].isin(best["restaurant_id"]).mean()
    log_step("a6_licence_check", endpoint=ENDPOINT, licences=len(lic), restaurant_like_licences=len(rl),
             restaurant_like_licences_found_in_osm=round(float(found), 4),
             osm_places_matched_to_licence=round(float(matched), 4),
             rule=f"<= {MATCH_DISTANCE_M} m and name token-set ratio >= {MATCH_MIN_SCORE}")
    print(f"Restaurant-type licences found in OSM: {found:.1%}  |  OSM places with a licence match: {matched:.1%}")


if __name__ == "__main__":
    main()
