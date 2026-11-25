"""Step D5 (the integration lead's main job): merge A + B + C + D into ONE restaurant-level table.

  base table (A, 2,639 rows)  <-  B html menus  <-  C pdf menus  <-  D ocr menus   (all joined on restaurant_id)

Decisions (also written to the data dictionary):
  * One row per OSM restaurant. Restaurants nobody scraped keep blank menu fields (never False/0).
  * Prices: take the highest-priority source that has priced dishes: html > pdf > ocr.
    Every source uses B's rule: median of each dish's lowest price, add-ons excluded, $1-$150.
  * Dietary / protein flags: True if ANY source (or an OSM diet tag) says yes; False if at least one
    source read the menu and none said yes; blank if no menu text was read anywhere.
  * menu_source says where the menu TEXT came from. 'html' with no price = a menu page was read but had no
    prices; 'none' = nothing readable. menu_status spells the cases out.
  * cuisine: A's standard group; blanks filled from B's menu-keyword guess, mapped to A's 22 groups.

Run:  python d5_integrate.py        -> outputs/D_integrated.csv, coverage_report.csv, data_dictionary.csv, ...
"""
import json
import re
import sys

import numpy as np
import pandas as pd

from d_common import *

sys.path.insert(0, str(REPO / "Person_A" / "code"))
from common import standardize_cuisine          # Person A's cuisine grouping, so vocabularies match

MIN_PRICE, MAX_PRICE = 1.0, 150.0
FLAG_COLS = ["vegan_option", "halal_option", "gluten_free_option", "high_protein_flag"]
OSM_DIET = {"vegan_option": "osm_diet_vegan", "halal_option": "osm_diet_halal", "gluten_free_option": "osm_diet_gluten_free"}


def read_flags(df):
    for c in FLAG_COLS:
        df[c] = to_bool_series(df[c]) if c in df else pd.array([pd.NA] * len(df), dtype="boolean")
    return df


def combine_flags(frames: list[pd.DataFrame], idx) -> pd.DataFrame:
    """ANY True -> True; else any False -> False; else missing. frames are indexed by restaurant_id."""
    out = pd.DataFrame(index=idx)
    for c in FLAG_COLS:
        stack = pd.concat([f[c].astype("Float64").reindex(idx) for f in frames], axis=1)
        out[c] = stack.astype(float).max(axis=1, skipna=True).map(lambda v: pd.NA if pd.isna(v) else bool(v)).astype("boolean")
    return out


def load_b(base_ids):
    b = pd.read_csv(B_CLEAN_CSV).drop_duplicates("restaurant_id").set_index("restaurant_id")
    b = read_flags(b)
    b["text_read"] = b["high_protein_flag"].notna()     # B only sets flags when menu text was obtained
    b["priced"] = b["n_menu_items"].fillna(0) > 0
    return b


def load_c():
    """Person C's file is one row per menu ITEM -> aggregate to one row per restaurant, B's rules."""
    if not C_ITEMS_CSV.exists():
        return pd.DataFrame()
    c = pd.read_csv(C_ITEMS_CSV)
    c = c[(c.price >= MIN_PRICE) & (c.price <= MAX_PRICE) & (c.menu_category.fillna("main") != "addon")]
    c["_k"] = c.item_name.str.lower().str.strip()
    dishes = c.groupby(["restaurant_id", "_k"]).price.min().reset_index()      # one (lowest) price per dish
    agg = dishes.groupby("restaurant_id").agg(n_menu_items=("price", "size"), median_entree_price=("price", "median"))
    agg["median_entree_price"] = agg.median_entree_price.round(2)
    flags = c.groupby("restaurant_id").agg(vegan_option=("vegan_keyword", "any"), halal_option=("halal_keyword", "any"),
                                           gluten_free_option=("gluten_free_keyword", "any"),
                                           high_protein_flag=("high_protein_keyword", "any"))
    out = agg.join(flags)
    out["date"] = c.groupby("restaurant_id").found_date.max()
    out["text_read"], out["priced"] = True, True
    return read_flags(out)


def load_d():
    if not D_OCR_MENUS.exists() or D_OCR_MENUS.stat().st_size < 5:
        return pd.DataFrame()
    d = pd.read_csv(D_OCR_MENUS).drop_duplicates("restaurant_id").set_index("restaurant_id")
    if d.empty:
        return pd.DataFrame()
    d = read_flags(d)
    d["text_read"] = d["high_protein_flag"].notna()
    d["priced"] = d["n_menu_items"].fillna(0) > 0
    d["date"] = d["date_acquired"]
    return d


def main():
    base = pd.read_csv(BASE_CSV)
    assert base.restaurant_id.is_unique
    idx = pd.Index(base.restaurant_id, name="restaurant_id")
    b, c, d = load_b(idx), load_c(), load_d()
    unknown = {k: int((~s.index.isin(idx)).sum()) for k, s in [("B", b), ("C", c), ("D", d)] if len(s)}
    assert not any(unknown.values()), f"ids not in the base table: {unknown}"

    r = base.set_index("restaurant_id").copy()

    # ---------- flags: combine the sources, then the OSM diet tags (yes/only -> True)
    srcs = [x for x in (b, c, d) if len(x)]
    flags = combine_flags(srcs, idx)
    for f, osm in OSM_DIET.items():
        osm_yes = r[osm].astype(str).str.lower().isin(["yes", "only"])
        flags[f] = flags[f].astype("boolean").mask(osm_yes, True)
    for f in FLAG_COLS:
        r[f] = flags[f]

    # ---------- prices: highest-priority source with priced dishes
    r["n_menu_items"], r["median_entree_price"] = np.nan, np.nan
    r["menu_source"], r["menu_date_acquired"] = "none", pd.NA
    contributed = pd.Series("", index=idx)
    priority = [("html", b.assign(date=b.get("date_acquired"))), ("pdf", c), ("ocr", d)]
    for name, src in reversed(priority):                       # write low priority first, high priority overwrites
        if not len(src):
            continue
        p = src[src.priced].index
        r.loc[p, "n_menu_items"] = src.loc[p, "n_menu_items"]
        r.loc[p, "median_entree_price"] = src.loc[p, "median_entree_price"]
        r.loc[p, "menu_source"] = name
        r.loc[p, "menu_date_acquired"] = src.loc[p, "date"]
    for name, src in priority:
        if len(src):
            p = src[src.priced].index
            contributed.loc[p] = contributed.loc[p].where(contributed.loc[p] == "", contributed.loc[p] + ";") + name

    # ---------- menu read but no prices: keep the flags, say so
    text_only_b = b.index[b.text_read & ~b.priced]
    text_only_c = c.index[c.text_read & ~c.priced] if len(c) else []
    text_only_d = d.index[d.text_read & ~d.priced] if len(d) else []
    for name, ids, src in (("ocr", text_only_d, d), ("pdf", text_only_c, c), ("html", text_only_b, b)):
        ids = pd.Index(ids).intersection(r.index[r.menu_source == "none"])
        if len(ids):
            r.loc[ids, "menu_source"] = name
            r.loc[ids, "menu_date_acquired"] = src.loc[ids, "date_acquired" if "date_acquired" in src else "date"]
    zero = b.index[(b.menu_source == "html") & (b.n_menu_items == 0)]
    r.loc[zero.intersection(r.index[r.n_menu_items.isna()]), "n_menu_items"] = 0      # B: read, no usable dish

    pdf_pending = b.index[(b.menu_source == "pdf") & ~b.text_read].difference(c.index if len(c) else [])
    pdf_pending = pdf_pending.intersection(r.index[r.menu_source == "none"])
    scraped = r.index.isin(b.index)
    has_price = r.median_entree_price.notna()
    any_text = r[FLAG_COLS[3]].notna() | has_price
    r["menu_status"] = np.select(
        [has_price, any_text & r.menu_source.ne("none"), r.index.isin(pdf_pending), scraped & r.menu_source.eq("none")],
        ["priced", "text_only", "pdf_not_yet_extracted", "no_menu_found"], default="not_scraped")
    r["menu_sources_all"] = contributed.replace("", pd.NA)
    r["price_available"] = has_price

    # ---------- cuisine: fill blanks from B's menu-keyword guess, in A's vocabulary
    r["cuisine_source"] = np.where(r.cuisine_primary.notna(), "osm", None)
    guess = b["cuisine_primary"].map(standardize_cuisine).reindex(idx)
    fill = r.cuisine_primary.isna() & guess.notna().values
    r.loc[fill, "cuisine_primary"] = guess[fill.values]
    r.loc[fill, "cuisine_source"] = "menu_keywords"

    # ---------- provenance: one tag per modality that touched the row
    tags = pd.Series("", index=idx)
    for name, ids in (("html_scrape", b.index[b.text_read | b.priced]), ("pdf_extract", c.index if len(c) else []),
                      ("ocr", d.index[d.text_read | d.priced] if len(d) else [])):
        tags.loc[pd.Index(ids)] = tags.loc[pd.Index(ids)] + ";" + name
    r["source_flags"] = r["source_flags"].astype(str) + tags
    r["scraped_in_B_sample"] = scraped

    r = r.reset_index()
    cols = list(base.columns) + ["scraped_in_B_sample", "menu_source", "menu_status", "menu_sources_all", "n_menu_items",
                                 "median_entree_price", "price_available"] + FLAG_COLS + ["menu_date_acquired", "cuisine_source"]
    r = r[cols]
    for f in FLAG_COLS:
        r[f] = r[f].astype("boolean")
    r.to_csv(D_INTEGRATED, index=False)

    checks = run_checks(r, base, b, c, d)
    coverage(r, b, c, d)
    write_dictionary()
    log_step("d5_integrate", rows=len(r), by_menu_source=r.menu_source.value_counts().to_dict(),
             by_menu_status=r.menu_status.value_counts().to_dict(), checks=checks, ids_not_in_base=unknown)
    print(f"\nSaved {D_INTEGRATED.name}: {len(r)} rows x {len(r.columns)} columns")
    print(r.menu_status.value_counts().to_string())
    print("\nIntegrity checks:", json.dumps(checks, indent=1))


def run_checks(r, base, b, c, d):
    ck = {"rows_equal_base": len(r) == len(base), "restaurant_id_unique": bool(r.restaurant_id.is_unique),
          "all_B_ids_in_base": bool(b.index.isin(base.restaurant_id).all()),
          "menu_rows_have_date": bool(r.loc[r.menu_source != "none", "menu_date_acquired"].notna().all()),
          "every_row_has_provenance": bool(r.date_acquired.notna().all() and r.source_flags.notna().all()),
          "no_zero_or_negative_prices": bool((r.median_entree_price.dropna() > 0).all()),
          "prices_within_1_150": bool(r.median_entree_price.dropna().between(MIN_PRICE, MAX_PRICE).all()),
          "n_items_positive_when_priced": bool((r.loc[r.price_available, "n_menu_items"] > 0).all()),
          "B_chain_flag_matches_A": bool((b.is_chain == base.set_index("restaurant_id").loc[b.index, "is_chain"]).all()),
          "B_neighborhood_matches_A": bool((b.neighborhood_id == base.set_index("restaurant_id").loc[b.index, "neighborhood_id"]).all()),
          "coords_inside_calgary_bbox": bool(r.lat.between(50.8, 51.3).all() and r.lon.between(-114.4, -113.8).all())}
    # overlap between sources: a restaurant priced by two sources is resolved by priority, but report it
    src_sets = {"html": set(b.index[b.priced]), "pdf": set(c.index) if len(c) else set(), "ocr": set(d.index[d.priced]) if len(d) else set()}
    ck["restaurants_priced_by_2plus_sources"] = len(src_sets["html"] & src_sets["pdf"]) + len(src_sets["html"] & src_sets["ocr"]) + len(src_sets["pdf"] & src_sets["ocr"])
    return ck


def coverage(r, b, c, d):
    """The coverage report the blueprint asks for, against the right denominators."""
    n_all, n_web = len(r), int(r.website.notna().sum())
    s = r[r.scraped_in_B_sample]

    def row(metric, num, den, note=""):
        return {"metric": metric, "count": int(num), "denominator": int(den), "pct": round(100 * num / den, 1) if den else np.nan, "note": note}

    rows = [row("restaurants in dataset (OSM)", n_all, n_all),
            row("with a website", n_web, n_all, "OSM website tag"),
            row("in Person B's scrape sample", len(s), n_web, "of restaurants with a website"),
            row("menu text read (any source)", (r.menu_source != "none").sum(), len(s), "of the scraped sample"),
            row("priced menu (n_menu_items > 0)", r.price_available.sum(), len(s), "of the scraped sample"),
            row("  ... from html", (r.menu_source == "html").sum() - ((r.menu_source == "html") & ~r.price_available).sum(), len(s)),
            row("  ... from pdf (Person C)", ((r.menu_source == "pdf") & r.price_available).sum(), len(s)),
            row("  ... from ocr (Person D)", ((r.menu_source == "ocr") & r.price_available).sum(), len(s)),
            row("matched to an OCR record (any)", (len(d)), len(s), "rows in D_ocr_menus.csv")]
    for f in FLAG_COLS:
        k = s[f].notna()
        rows.append(row(f"{f} known", k.sum(), len(s), "of the scraped sample (includes OSM diet tags set to True)"))
        rows.append(row(f"{f} = True (share of known)", s.loc[k, f].astype(bool).sum(), k.sum()))
    osm_only = r[~r.scraped_in_B_sample & r[FLAG_COLS[:3]].notna().any(axis=1)]
    rows.append(row("outside sample: flag True only from an OSM diet tag", len(osm_only), n_all,
                    "not comparable to scraped rows (never False) - excluded from Figure 2"))
    rows += [row("cuisine known (A's OSM group)", (r.cuisine_source == "osm").sum(), n_all),
             row("cuisine known after menu-keyword fill", r.cuisine_primary.notna().sum(), n_all),
             row("PDF-only menus still not extracted", (r.menu_status == "pdf_not_yet_extracted").sum(), len(s), "needs Person C")]
    out = pd.DataFrame(rows)
    out.to_csv(OUTPUTS / "coverage_report.csv", index=False)

    q = s.assign(q=pd.read_csv(B_CLEAN_CSV).set_index("restaurant_id").nbhd_income_quartile.reindex(s.restaurant_id).values)
    byq = q.groupby("q", dropna=False).agg(restaurants=("restaurant_id", "size"), priced=("price_available", "sum"),
                                           vegan_known=("vegan_option", "count"), protein_known=("high_protein_flag", "count"))
    byq.to_csv(OUTPUTS / "coverage_by_income_quartile.csv")
    ch = s.groupby("is_chain").agg(restaurants=("restaurant_id", "size"), priced=("price_available", "sum"), protein_known=("high_protein_flag", "count"),
                                   protein_true=("high_protein_flag", lambda x: int(x.dropna().astype(bool).sum())))
    ch.to_csv(OUTPUTS / "coverage_chain_vs_independent.csv")
    print(out.to_string(index=False))


DICTIONARY = [
    ("restaurant_id", "string", "API (OSM)", "OSM element id, shared key (e.g. node/123)", "never missing"),
    ("name, lat, lon, amenity_type, is_chain, brand, cuisine_raw, website, opening_hours", "mixed", "API (OSM)", "As delivered by Person A (see SCHEMA.md)", "see Person A's notes"),
    ("cuisine_primary", "category", "API (OSM) + html scrape", "A's 22 cuisine groups; blanks filled from B's menu-keyword guess (cuisine_source says which)", "blank = no OSM tag and no confident guess"),
    ("osm_diet_vegan / _vegetarian / _halal / _gluten_free", "string", "API (OSM)", "OSM diet tags; yes/only counted as True in the flags below", "blank = untagged (unknown, never 'no')"),
    ("neighborhood_id, neighborhood_name, sector", "string", "Geospatial", "City of Calgary community (point-in-polygon)", "never missing"),
    ("dist_nearest_transit_m, stops_within_400m", "float/int", "Geospatial (GTFS)", "Metres to nearest Calgary Transit stop; stops within 400 m", "never missing"),
    ("nbhd_median_income, nbhd_pop_density", "float", "API (Census) + geospatial", "Neighbourhood median household income 2020; residents per km2", "blank = no census income (industrial/park/new suburb/suppressed)"),
    ("date_acquired", "date", "Provenance", "When Person A downloaded the OSM record", "never missing"),
    ("source_flags", "string", "Provenance", "Modalities that touched the row: osm_api;geospatial;census_api + html_scrape / pdf_extract / ocr", "never missing"),
    ("scraped_in_B_sample", "bool", "Provenance", "True if Person B tried this restaurant's website", "never missing"),
    ("menu_source", "category", "Provenance", "Where the menu text came from: html / pdf / ocr / none. html with no price = a menu page was read but had no prices", "none = nothing readable or not scraped"),
    ("menu_status", "category", "Provenance", "priced / text_only / pdf_not_yet_extracted / no_menu_found / not_scraped", "never missing"),
    ("menu_sources_all", "string", "Provenance", "All sources that produced priced dishes, e.g. html;ocr", "blank = no priced dishes"),
    ("n_menu_items", "int", "Scraping / PDF / OCR", "Unique priced dishes after cleaning (add-ons excluded)", "blank = no priced menu; 0 = menu read, no usable dishes"),
    ("median_entree_price", "float, CAD", "Scraping / PDF / OCR", "Median of each dish's lowest price (B's rule, $1-$150). It includes sides, so it is a typical DISH price, not strictly entrees", "blank = unknown, never 0"),
    ("price_available", "bool", "Derived", "True when median_entree_price is present", "never missing"),
    ("vegan_option, halal_option, gluten_free_option", "bool", "Scraping / PDF / OCR + OSM tags", "True if any source or OSM tag says so; False only if a menu was read and none says so", "blank = no menu text read (unknown)"),
    ("high_protein_flag", "bool", "Scraping / PDF / OCR", "Menu claim ('high protein', 'protein bowl') or 'NN g protein'. A marketing claim, not verified nutrition", "blank = no menu text read"),
    ("menu_date_acquired", "date", "Provenance", "Date the menu page / PDF / image was fetched", "blank where menu_source = none"),
    ("cuisine_source", "category", "Provenance", "osm or menu_keywords", "blank where cuisine unknown"),
]


def write_dictionary():
    pd.DataFrame(DICTIONARY, columns=["field", "type", "modality / source", "meaning", "missing means"]).to_csv(
        OUTPUTS / "data_dictionary.csv", index=False)


if __name__ == "__main__":
    main()
