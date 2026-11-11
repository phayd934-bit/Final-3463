"""Day 22: one table matching the team schema. Send data/restaurants_raw.csv to Person D.

Rules (document these in the data dictionary):
- menu_source = "html" if priced items were extracted from the restaurant's web page,
  "pdf" if the site only offers PDF menus (Person C fills the items), otherwise "none".
  It is based on items actually extracted, not on the scraper's page_type label.
- Dietary and protein flags are NaN (unknown) unless menu text was obtained: priced items,
  or a fetched menu page (e.g. A&W lists dishes but no prices). Never False by default,
  otherwise "no menu online" would read as "no vegan options" and bias the comparisons.
- An OSM diet:* = yes tag sets the matching flag to True even when the scrape found nothing.
"""
import pandas as pd
from config import *


def osm_yes(df, col):
    if col not in df:
        return pd.Series(False, index=df.index)
    return df[col].astype(str).str.lower().eq("yes")


def combine(scraped, osm):
    """Scraped flag (may be NaN), forced True where OSM already says yes."""
    return scraped.astype("boolean").where(~osm, True)


sample = pd.read_csv(SAMPLE_OK)
log = read_log()[["restaurant_id", "page_type", "status", "date", "menu_file"]]
items = pd.read_csv(DATA / "items.csv")
flags = pd.read_csv(DATA / "flags.csv")

agg = items.groupby("restaurant_id").agg(n_menu_items=("price", "size"),
                                         median_entree_price=("price", "median")).reset_index()

df = (sample.merge(log, on="restaurant_id", how="left")
            .merge(agg, on="restaurant_id", how="left")
            .merge(flags, on="restaurant_id", how="left"))

# Person A's file has no lat/lon; Person D fills them from the master OSM table by restaurant_id.
for c in ["lat", "lon", "brand", "cuisine"]:
    if c not in df:
        df[c] = pd.NA

has_items = df["n_menu_items"].fillna(0) > 0
has_menu_page = df["menu_file"].fillna("").astype(str).str.len() > 0
menu_text = (has_items | has_menu_page) & df["status"].eq("ok")

df["menu_source"] = "none"
df.loc[df["page_type"].eq("pdf_only"), "menu_source"] = "pdf"
df.loc[has_items, "menu_source"] = "html"

# Unknown, not False, where no menu text was obtained
for c in ["vegan", "halal", "gluten_free", "high_protein", "cuisine_inferred"]:
    df[c] = df[c].where(menu_text)

df["cuisine_primary"] = (df["cuisine"].astype("string").str.split(";").str[0].str.strip()
                         .fillna(df["cuisine_inferred"]))
df["vegan_option"] = combine(df["vegan"], osm_yes(df, "diet:vegan"))
df["halal_option"] = combine(df["halal"], osm_yes(df, "diet:halal"))
df["gluten_free_option"] = combine(df["gluten_free"], osm_yes(df, "diet:gluten_free"))
df["high_protein_flag"] = df["high_protein"].astype("boolean")
df["date_acquired"] = df["date"]
df["source_flags"] = "osm"
df.loc[df["status"].eq("ok"), "source_flags"] = "osm|scrape"

cols = ["restaurant_id", "name", "lat", "lon", "is_chain", "brand", "cuisine_primary", "website",
        "menu_source", "n_menu_items", "median_entree_price", "vegan_option", "halal_option",
        "gluten_free_option", "high_protein_flag", "neighborhood_id", "nbhd_income_quartile",
        "date_acquired", "source_flags"]
df[cols].to_csv(DATA / "restaurants_raw.csv", index=False)

print("Saved data/restaurants_raw.csv", len(df), "rows\n")
print("menu_source:\n" + df["menu_source"].value_counts().to_string())
print(f"\nMenu text obtained (flags known): {menu_text.sum()} of {len(df)}")
for c in ["vegan_option", "halal_option", "gluten_free_option", "high_protein_flag"]:
    known = df[c].notna()
    print(f"{c:20s} known for {known.sum():3d}, True for {int(df.loc[known, c].sum()):3d} "
          f"({df.loc[known, c].astype(float).mean():.0%} of known)")
by_chain = df[df["menu_source"].eq("html")].groupby("is_chain").size()
print("\nRestaurants with an HTML menu, chain vs independent:\n" + by_chain.to_string())

# Validation of cuisine inference: where OSM has a cuisine tag, does the menu keyword guess agree?
chk = df[df["cuisine"].notna() & df["cuisine_inferred"].notna()]
if len(chk):
    osm = chk["cuisine"].astype(str).str.lower()
    agree = [inf in o or (inf == "italian" and "pizza" in o) for inf, o in zip(chk["cuisine_inferred"], osm)]
    print(f"\nCuisine inference agrees with OSM tag: {sum(agree)}/{len(chk)} = {sum(agree)/len(chk):.0%}")
