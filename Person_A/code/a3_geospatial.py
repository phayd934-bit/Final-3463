"""
a3_geospatial.py - PERSON A, MODALITY: Geospatial data

Downloads three map layers, converts them all to one metre-based coordinate
reference system (EPSG:26911, NAD83 / UTM zone 11N) and joins them:

  * City of Calgary Community District Boundaries (Open Calgary, surr-xmvs)
      -> our "neighbourhoods" (neighborhood_id = the City's community code)
  * Calgary Transit GTFS feed (Open Calgary, npk7-z3bj) -> stops.txt
  * Statistics Canada 2021 dissemination-area (DA) boundaries (ArcGIS REST API)

Joins
  1. restaurants -> neighbourhood   point-in-polygon; points that fall just
     outside every polygon (e.g. on a boundary road) take the nearest polygon
     within 50 m.
  2. restaurants -> transit         distance to the nearest stop
     (dist_nearest_transit_m) and number of stops within 400 m.
  3. DAs -> neighbourhood           areal weighting: DA polygons are overlaid
     on neighbourhood polygons; a DA split between two neighbourhoods gives
     each a share of its population/households proportional to area.
     nbhd_median_income = household-weighted mean of the DA median incomes
     (an APPROXIMATION of the true neighbourhood median - medians can't be
     added exactly; DAs whose income StatCan suppressed are skipped).
  4. Quality check: population summed over DAs vs. the City's exact 2021
     census population for each neighbourhood.

Outputs (data/interim/): restaurants_geo.csv, neighborhoods_base.csv,
                         neighborhoods.gpkg, transit_stops.csv
Run:  python a3_geospatial.py      (after a1 and a2)
Licences: Open Government Licence - City of Calgary; Open Government Licence - Canada (StatCan).
"""

import io
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd

from common import (CALGARY_CD, INTERIM, PROJECTED, RAW, WGS84, download_once, get_session,
                    log_step, save_json)

BOUNDARIES_URL = "https://data.calgary.ca/resource/surr-xmvs.geojson?$limit=5000"
GTFS_URL = "https://data.calgary.ca/download/npk7-z3bj/application%2Fx-zip-compressed"
DA_URL = ("https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/"
          "MapServer/12/query")
DA_PAGE = 250                      # the server errors on very large single requests
NEAREST_FALLBACK_M = 50
WALK_BUFFER_M = 400
GEO_RAW = RAW / "geo"


def load_neighbourhoods() -> gpd.GeoDataFrame:
    path = download_once(BOUNDARIES_URL, GEO_RAW / "community_district_boundaries.geojson")
    g = gpd.read_file(path)
    boundary_date = str(pd.to_datetime(g["modified_dt"]).max().date())
    g = g.to_crs(PROJECTED).rename(columns={"comm_code": "neighborhood_id", "name": "neighborhood_name",
                                            "class": "nbhd_class"})
    g["area_km2"] = (g.geometry.area / 1e6).round(3)
    cols = ["neighborhood_id", "neighborhood_name", "nbhd_class", "sector", "srg", "area_km2", "geometry"]
    return g[cols], boundary_date


def load_stops() -> tuple[gpd.GeoDataFrame, str]:
    path = download_once(GTFS_URL, GEO_RAW / "CT_GTFS.zip")
    with zipfile.ZipFile(path) as z:
        stops = pd.read_csv(io.BytesIO(z.read("stops.txt")), dtype={"stop_id": str})
        feed_dates = "unknown"
        if "calendar.txt" in z.namelist():
            cal = pd.read_csv(io.BytesIO(z.read("calendar.txt")))
            feed_dates = f"{cal['start_date'].min()}-{cal['end_date'].max()}"
    if "location_type" in stops:                    # keep boarding points only
        stops = stops[stops["location_type"].fillna(0).astype(int) == 0]
    g = gpd.GeoDataFrame(stops[["stop_id", "stop_name"]],
                         geometry=gpd.points_from_xy(stops.stop_lon, stops.stop_lat), crs=WGS84)
    return g.to_crs(PROJECTED), feed_dates


def load_das() -> gpd.GeoDataFrame:
    """DA polygons for census division 4806 from StatCan's ArcGIS REST API,
    requested in pages of 250 and saved as one GeoJSON file."""
    path = GEO_RAW / "statcan_da_boundaries_cd4806.geojson"
    if not path.exists():
        session, features, offset = get_session(), [], 0
        while True:
            params = {"where": f"DAUID LIKE '{CALGARY_CD}%'", "outFields": "DAUID,DGUID,LANDAREA",
                      "outSR": 4326, "orderByFields": "DAUID", "resultOffset": offset,
                      "resultRecordCount": DA_PAGE, "f": "geojson"}
            r = session.get(DA_URL, params=params, timeout=180)
            r.raise_for_status()
            page = r.json()["features"]
            features += page
            print(f"  DA boundaries: {len(features)} downloaded")
            if len(page) < DA_PAGE:
                break
            offset += DA_PAGE
        save_json({"type": "FeatureCollection", "features": features}, path)
    return gpd.read_file(path).to_crs(PROJECTED)


def assign_neighbourhood(points: gpd.GeoDataFrame, nb: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    keep = ["neighborhood_id", "neighborhood_name", "nbhd_class", "sector", "geometry"]
    j = gpd.sjoin(points, nb[keep], how="left", predicate="within").drop(columns="index_right")
    j = j[~j.index.duplicated(keep="first")]
    missing = j["neighborhood_id"].isna()
    if missing.any():
        near = gpd.sjoin_nearest(points.loc[missing], nb[keep], how="left",
                                 max_distance=NEAREST_FALLBACK_M).drop(columns="index_right")
        near = near[~near.index.duplicated(keep="first")]
        for c in keep[:-1]:
            j.loc[near.index, c] = near[c]
    return j


def main():
    nb, boundary_date = load_neighbourhoods()
    stops, gtfs_dates = load_stops()
    das = load_das()
    print(f"{len(nb)} neighbourhoods | {len(stops)} transit stops | {len(das)} DAs")

    # ---- 1 + 2. restaurants -> neighbourhood + transit ----------------------------
    r = pd.read_csv(INTERIM / "osm_restaurants.csv")
    rest = gpd.GeoDataFrame(r, geometry=gpd.points_from_xy(r.lon, r.lat), crs=WGS84).to_crs(PROJECTED)
    # Clean-step check (blueprint Step 3): every point must lie inside the city
    city_shape = nb.geometry.union_all()
    outside = int((~rest.geometry.within(city_shape.buffer(NEAREST_FALLBACK_M))).sum())
    rest = assign_neighbourhood(rest, nb)
    near = gpd.sjoin_nearest(rest[["geometry"]], stops[["stop_id", "geometry"]], how="left",
                             distance_col="dist_nearest_transit_m")
    near = near[~near.index.duplicated(keep="first")]
    rest["dist_nearest_transit_m"] = near["dist_nearest_transit_m"].round(1)
    buf = rest[["geometry"]].copy()
    buf["geometry"] = buf.buffer(WALK_BUFFER_M)
    n_stops = gpd.sjoin(buf, stops[["geometry"]], predicate="contains").groupby(level=0).size()
    rest["stops_within_400m"] = n_stops.reindex(rest.index).fillna(0).astype(int)
    rest.drop(columns="geometry").to_csv(INTERIM / "restaurants_geo.csv", index=False)

    # ---- 3. DAs -> neighbourhood (income + population roll-up) -------------------------
    # Areal weighting: a DA that straddles two neighbourhoods is split between
    # them in proportion to area (new suburbs often share one large DA).
    census = pd.read_csv(INTERIM / "census_da.csv", dtype={"dguid": str})
    das = das.merge(census, left_on="DGUID", right_on="dguid", how="left")
    das["da_area"] = das.geometry.area
    pieces = gpd.overlay(das, nb[["neighborhood_id", "geometry"]], how="intersection",
                         keep_geom_type=True)
    pieces["share"] = pieces.geometry.area / pieces["da_area"]
    pieces = pieces[pieces["share"] >= 0.01]                    # ignore slivers (<1% of a DA)
    pieces["pop_part"] = pieces["population_2021"] * pieces["share"]
    pieces["hh_part"] = pieces["households_2021"] * pieces["share"]
    pieces["w"] = pieces["hh_part"].where(pieces["median_hh_income_2020"].notna() &
                                          (pieces["hh_part"] > 0))
    pieces["w_income"] = pieces["w"] * pieces["median_hh_income_2020"]
    g = pieces.groupby("neighborhood_id")
    da_roll = pd.DataFrame({
        "n_da": g["DGUID"].nunique(),
        "n_da_income_missing": g.apply(lambda d: int(d.loc[d["median_hh_income_2020"].isna(),
                                                           "DGUID"].nunique())),
        "da_population_sum": g["pop_part"].sum(min_count=1).round(),
        "nbhd_households": g["hh_part"].sum(min_count=1).round(),
        "nbhd_median_income": (g["w_income"].sum(min_count=1) / g["w"].sum(min_count=1)).round(-2),
    })

    # ---- 4. neighbourhood table -----------------------------------------------------
    city = pd.read_csv(INTERIM / "census_community_city.csv")
    city = city.rename(columns={"community_code": "neighborhood_id"})[["neighborhood_id", "city_census_pop_2021"]]
    stop_counts = gpd.sjoin(stops, nb[["neighborhood_id", "geometry"]], predicate="within") \
                     .groupby("neighborhood_id").size()
    base = nb.merge(city, on="neighborhood_id", how="left") \
             .merge(da_roll, left_on="neighborhood_id", right_index=True, how="left")
    # Population: the City's exact community figure; DA sum only if the City has none
    base["nbhd_population"] = base["city_census_pop_2021"].fillna(base["da_population_sum"])
    base["population_source"] = np.where(base["city_census_pop_2021"].notna(), "city_census",
                                         np.where(base["da_population_sum"].notna(), "statcan_da_estimate",
                                                  "none"))
    base["nbhd_pop_density"] = (base["nbhd_population"] / base["area_km2"]).round(1)
    base["n_transit_stops"] = base["neighborhood_id"].map(stop_counts).fillna(0).astype(int)
    base["stops_per_km2"] = (base["n_transit_stops"] / base["area_km2"]).round(2)
    both = (base["city_census_pop_2021"] > 100) & base["da_population_sum"].notna()
    base["pop_check_pct_diff"] = np.where(
        both, ((base["da_population_sum"] - base["city_census_pop_2021"])
               / base["city_census_pop_2021"] * 100).round(1), np.nan)

    base.to_file(INTERIM / "neighborhoods.gpkg", layer="neighborhoods", driver="GPKG")
    base.drop(columns="geometry").to_csv(INTERIM / "neighborhoods_base.csv", index=False)
    stops.to_crs(WGS84).assign(lon=lambda d: d.geometry.x, lat=lambda d: d.geometry.y) \
         .drop(columns="geometry").to_csv(INTERIM / "transit_stops.csv", index=False)

    resid = base[base["nbhd_class"] == "Residential"]
    check = base.loc[both, "pop_check_pct_diff"].abs()
    log_step("a3_geospatial", crs=PROJECTED, boundaries_url=BOUNDARIES_URL,
             boundaries_last_modified=boundary_date, gtfs_url=GTFS_URL, gtfs_service_dates=gtfs_dates,
             da_boundaries_url=DA_URL, neighbourhoods=len(nb), transit_stops=len(stops),
             das=len(das), das_overlapping_city=int(pieces["DGUID"].nunique()),
             restaurants_outside_city_boundary=outside,
             restaurants_without_neighbourhood=int(rest["neighborhood_id"].isna().sum()),
             median_dist_nearest_transit_m=float(rest["dist_nearest_transit_m"].median()),
             residential_with_income=f"{int(resid['nbhd_median_income'].notna().sum())}/{len(resid)}",
             residential_with_population=f"{int(resid['nbhd_population'].notna().sum())}/{len(resid)}",
             pop_check_median_abs_pct_diff=round(float(check.median()), 1),
             pop_check_within_10pct=round(float((check <= 10).mean()), 3))
    print(f"Restaurants without a neighbourhood: {rest['neighborhood_id'].isna().sum()}")
    print(f"DA-vs-City population: median |difference| {check.median():.1f}% "
          f"({(check <= 10).mean():.0%} of neighbourhoods within 10%)")


if __name__ == "__main__":
    main()
