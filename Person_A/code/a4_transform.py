"""
a4_transform.py - PERSON A, STEP 4: Transform + neighbourhood aggregation

Mode 1 - now (no menu data yet):
    python a4_transform.py
  Builds the files teammates need (handoff/):
    restaurants_base.csv     master restaurant table, key = restaurant_id
    scrape_candidates.csv    restaurants with a website (for Person B's sample)
    neighborhoods.csv/.gpkg  neighbourhood summary: restaurant count, restaurants
                             per 1,000 residents, cuisine diversity, share of chains,
                             transit distance, income, density, income quartile

Mode 2 - after Person D has integrated the menu data:
    python a4_transform.py --integrated "path/to/D_integrated.csv"
  D's file needs restaurant_id plus the menu fields from SCHEMA.md
  (menu_source, n_menu_items, median_entree_price, vegan_option, halal_option,
  gluten_free_option, high_protein_flag). Adds:
    price_tier                low / mid / high = citywide thirds of median_entree_price
    neighbourhood shares      vegan / halal / gluten-free / high-protein (among
                              restaurants whose menu was read) + median price
  and writes outputs/: restaurants_transformed.csv, neighborhood_summary.csv/.gpkg,
  fig2_dietary_by_income_quartile.csv, fig3_protein_chain_vs_independent.csv
"""

import argparse
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from common import HANDOFF, INTERIM, OUTPUTS, TODAY, log_step, shannon_diversity

LOW_RESIDENTIAL_POP = 1000      # density per resident is meaningless below this
PLATFORM_HOSTS = (r"facebook|instagram|yelp|doordash|skipthedishes|ubereats|tripadvisor|"
                  r"linktr\.ee|google\.|tiktok|twitter|x\.com")
MENU_SOURCES = {"html", "pdf", "ocr"}
FLAGS = {"vegan_option": "share_vegan", "halal_option": "share_halal",
         "gluten_free_option": "share_gluten_free", "high_protein_flag": "share_high_protein"}

BASE_COLUMNS = ["restaurant_id", "name", "lat", "lon", "amenity_type", "is_chain", "brand",
                "cuisine_primary", "cuisine_raw", "website", "opening_hours",
                "osm_diet_vegan", "osm_diet_vegetarian", "osm_diet_halal", "osm_diet_gluten_free",
                "neighborhood_id", "neighborhood_name", "sector", "dist_nearest_transit_m",
                "stops_within_400m", "nbhd_median_income", "nbhd_pop_density",
                "date_acquired", "source_flags"]


def to_bool(s: pd.Series) -> pd.Series:
    """Accept True/False, yes/no, 1/0 from teammates' files; blanks stay missing."""
    m = s.map(lambda x: x if isinstance(x, bool) else
              {"true": True, "yes": True, "1": True, "y": True,
               "false": False, "no": False, "0": False, "n": False}.get(str(x).strip().lower()))
    return m.astype("boolean")


def build_base():
    rest = pd.read_csv(INTERIM / "restaurants_geo.csv")
    nb = pd.read_csv(INTERIM / "neighborhoods_base.csv")
    rest = rest.merge(nb[["neighborhood_id", "nbhd_median_income", "nbhd_pop_density"]],
                      on="neighborhood_id", how="left")
    rest["source_flags"] = "osm_api;geospatial" + np.where(rest["nbhd_median_income"].notna(),
                                                         ";census_api", "")
    return rest[BASE_COLUMNS], nb


def neighbourhood_summary(rest: pd.DataFrame, nb: pd.DataFrame, with_menus: bool) -> pd.DataFrame:
    g = rest.groupby("neighborhood_id")
    s = pd.DataFrame({
        "n_restaurants": g.size(),
        "n_full_service": g["amenity_type"].apply(lambda x: int((x == "restaurant").sum())),
        "n_fast_food": g["amenity_type"].apply(lambda x: int((x == "fast_food").sum())),
        "n_cafe": g["amenity_type"].apply(lambda x: int((x == "cafe").sum())),
        "cuisine_diversity": g["cuisine_primary"].apply(lambda x: shannon_diversity(x.value_counts().values)),
        "n_cuisines": g["cuisine_primary"].nunique(),
        "share_chain": g["is_chain"].mean().round(3),
        "median_dist_transit_m": g["dist_nearest_transit_m"].median().round(1),
        "mean_dist_transit_m": g["dist_nearest_transit_m"].mean().round(1),
        "share_within_400m_of_stop": g["dist_nearest_transit_m"].apply(lambda x: (x <= 400).mean()).round(3),
    })
    if with_menus:
        menu = rest[rest["has_menu_data"]]
        gm = menu.groupby("neighborhood_id")
        s["n_with_menu_data"] = gm.size()
        s["median_entree_price"] = gm["median_entree_price"].median().round(2)
        for flag, col in FLAGS.items():
            s[col] = gm[flag].apply(lambda x: x.dropna().astype(bool).mean() if x.notna().any()
                                    else np.nan).round(3)
        s["n_with_menu_data"] = s["n_with_menu_data"].fillna(0).astype(int)

    out = nb.merge(s, left_on="neighborhood_id", right_index=True, how="left")
    out["n_restaurants"] = out["n_restaurants"].fillna(0).astype(int)
    for c in ["n_full_service", "n_fast_food", "n_cafe"]:
        out[c] = out[c].fillna(0).astype(int)
    out["restaurants_per_1000"] = np.where(out["nbhd_population"] > 0,
                                           (out["n_restaurants"] / out["nbhd_population"] * 1000).round(2),
                                           np.nan)
    out["low_residential_flag"] = (out["nbhd_population"].fillna(0) < LOW_RESIDENTIAL_POP) | \
                                  (out["nbhd_class"] != "Residential")
    ok = out["nbhd_median_income"].notna() & ~out["low_residential_flag"]
    out.loc[ok, "nbhd_income_quartile"] = pd.qcut(out.loc[ok, "nbhd_median_income"], 4,
                                                  labels=["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"]).astype(str)
    return out


def wilson_ci(k: int, n: int, z: float = 1.96):
    """95% confidence interval for a proportion (Wilson score) - good for small n."""
    if n == 0:
        return np.nan, np.nan
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(centre - half, 3), round(centre + half, 3)


def write_gpkg(table: pd.DataFrame, path: Path):
    shapes = gpd.read_file(INTERIM / "neighborhoods.gpkg")[["neighborhood_id", "geometry"]]
    shapes.merge(table, on="neighborhood_id").to_file(path, layer="neighborhoods", driver="GPKG")


def main(integrated: str | None):
    base, nb = build_base()

    if integrated is None:
        # ---------------- Mode 1: handoff files -------------------------------
        base.to_csv(HANDOFF / "restaurants_base.csv", index=False)
        summary = neighbourhood_summary(base, nb, with_menus=False)
        summary.to_csv(HANDOFF / "neighborhoods.csv", index=False)
        write_gpkg(summary, HANDOFF / "neighborhoods.gpkg")
        quart = summary.set_index("neighborhood_id")["nbhd_income_quartile"]
        # Raw OSM tags B asked for (Oct 14): exact OSM column names, blanks left blank
        osm_raw = {"cuisine_raw": "cuisine", "osm_diet_vegan": "diet:vegan",
                   "osm_diet_halal": "diet:halal", "osm_diet_gluten_free": "diet:gluten_free",
                   "brand": "brand"}
        cand = base[base["website"].notna()][["restaurant_id", "name", "website", "amenity_type",
                                              "is_chain", "neighborhood_id", "neighborhood_name"]
                                             + list(osm_raw)].rename(columns=osm_raw).copy()
        cand["nbhd_income_quartile"] = cand["neighborhood_id"].map(quart)
        # Flag links that point at platforms whose terms forbid scraping, so B can skip them
        host = cand["website"].str.extract(r"https?://(?:www\.)?([^/]+)", expand=False).str.lower()
        cand["website_host"] = host
        cand["platform_site"] = host.str.contains(PLATFORM_HOSTS, na=False)
        cand.to_csv(HANDOFF / "scrape_candidates.csv", index=False)
        log_step("a4_transform_base", restaurants=len(base), neighbourhoods=len(summary),
                 scrape_candidates=len(cand),
                 duplicate_restaurant_ids=int(base["restaurant_id"].duplicated().sum()),
                 neighbourhoods_with_restaurants=int((summary["n_restaurants"] > 0).sum()))
        print(f"handoff/restaurants_base.csv   {len(base)} restaurants")
        print(f"handoff/scrape_candidates.csv  {len(cand)} with a website")
        print(f"handoff/neighborhoods.csv      {len(summary)} neighbourhoods")
        return

    # ---------------- Mode 2: after D's integration --------------------------------
    d = pd.read_csv(integrated)
    if "restaurant_id" not in d:
        raise SystemExit("The integrated file must have a restaurant_id column (see SCHEMA.md).")
    # A's base table is the master list; D's menu columns are added to it.
    # If D filled in a missing cuisine from menu keywords, that value is used.
    d = d.drop_duplicates("restaurant_id")
    d_extra = d.drop(columns=[c for c in BASE_COLUMNS if c in d.columns and c != "restaurant_id"])
    rest = base.merge(d_extra, on="restaurant_id", how="left")
    if "cuisine_primary" in d.columns:
        rest["cuisine_primary"] = rest["cuisine_primary"].fillna(
            rest["restaurant_id"].map(d.set_index("restaurant_id")["cuisine_primary"]))
    # D extends source_flags with the menu modalities (html_scrape / pdf_extract / ocr);
    # keep D's version so every row lists all the sources it came from.
    if "source_flags" in d.columns:
        rest["source_flags"] = rest["restaurant_id"].map(
            d.set_index("restaurant_id")["source_flags"]).fillna(rest["source_flags"])
    unmatched = int((~d["restaurant_id"].isin(base["restaurant_id"])).sum())
    for c in ["menu_source", "n_menu_items", "median_entree_price"] + list(FLAGS):
        if c not in rest:
            rest[c] = np.nan
    for f in FLAGS:
        rest[f] = to_bool(rest[f])
    rest["median_entree_price"] = pd.to_numeric(rest["median_entree_price"], errors="coerce")
    rest["has_menu_data"] = rest["menu_source"].astype(str).str.lower().isin(MENU_SOURCES) | \
        (pd.to_numeric(rest["n_menu_items"], errors="coerce").fillna(0) > 0)

    priced = rest["median_entree_price"].notna()
    rest["price_tier"] = pd.Series(pd.NA, index=rest.index, dtype="object")
    if priced.sum() >= 3:
        rest.loc[priced, "price_tier"] = pd.qcut(rest.loc[priced, "median_entree_price"].rank(method="first"),
                                                 3, labels=["low", "mid", "high"]).astype(str)
    summary = neighbourhood_summary(rest, nb, with_menus=True)
    rest = rest.merge(summary[["neighborhood_id", "nbhd_income_quartile", "low_residential_flag"]],
                      on="neighborhood_id", how="left")

    rest.to_csv(OUTPUTS / "restaurants_transformed.csv", index=False)
    summary.to_csv(OUTPUTS / "neighborhood_summary.csv", index=False)
    write_gpkg(summary, OUTPUTS / "neighborhood_summary.gpkg")

    menu = rest[rest["has_menu_data"]]
    fig2 = menu.groupby("nbhd_income_quartile").agg(
        restaurants_with_menu=("restaurant_id", "size"),
        share_vegan=("vegan_option", "mean"), share_halal=("halal_option", "mean"),
        share_gluten_free=("gluten_free_option", "mean"),
        share_high_protein=("high_protein_flag", "mean"),
        median_entree_price=("median_entree_price", "median")).round(3)
    fig2.to_csv(OUTPUTS / "fig2_dietary_by_income_quartile.csv")
    rows = []
    for chain, grp in menu.groupby("is_chain"):
        x = grp["high_protein_flag"].dropna().astype(bool)
        lo, hi = wilson_ci(int(x.sum()), len(x))
        rows.append({"group": "chain" if chain else "independent", "restaurants_with_menu": len(x),
                     "n_high_protein": int(x.sum()), "share_high_protein": round(x.mean(), 3) if len(x) else np.nan,
                     "ci95_low": lo, "ci95_high": hi})
    pd.DataFrame(rows).to_csv(OUTPUTS / "fig3_protein_chain_vs_independent.csv", index=False)

    log_step("a4_transform_integrated", integrated_file=Path(integrated).name, restaurants=len(rest),
             integrated_ids_not_in_base=unmatched,
             with_menu_data=int(rest["has_menu_data"].sum()), priced=int(priced.sum()),
             price_tier_cutoffs=[round(float(q), 2) for q in
                                 rest.loc[priced, "median_entree_price"].quantile([1 / 3, 2 / 3])]
             if priced.sum() >= 3 else None, run_date=TODAY)
    print(f"outputs/restaurants_transformed.csv  {len(rest)} rows ({rest['has_menu_data'].sum()} with menu data)")
    print(fig2.to_string())
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--integrated", help="Person D's integrated restaurant CSV")
    main(ap.parse_args().integrated)
