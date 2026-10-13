"""Day 22: one table matching the team schema. Send data/restaurants_raw.csv to Person D.
Rule: a flag is NaN (unknown) if the site was not scraped, never False. Otherwise the protein chart is biased.
"""
import pandas as pd
from config import *


def osm_yes(df, col):
    if col not in df:
        return pd.Series(False, index=df.index)
    return df[col].astype(str).str.lower().eq("yes")


def combine(scraped, osm):
    """Scraped flag, forced True if OSM already says yes."""
    return scraped.astype("boolean").where(~osm, True)


sample = pd.read_csv(SAMPLE_OK)
log = read_log()[["restaurant_id", "page_type", "status", "date"]]
items = pd.read_csv(DATA / "items.csv")
flags = pd.read_csv(DATA / "flags.csv")

agg = items.groupby("restaurant_id").agg(n_menu_items=("price", "size"),
                                         median_entree_price=("price", "median")).reset_index()

df = (sample.merge(log, on="restaurant_id", how="left")
            .merge(agg, on="restaurant_id", how="left")
            .merge(flags, on="restaurant_id", how="left"))

# Person A's candidate file has no lat/lon/brand/cuisine. Add them as blank here;
# Person D fills them from the master OSM table when merging by restaurant_id.
for c in ["lat", "lon", "brand", "cuisine"]:
    if c not in df:
        df[c] = pd.NA
df["cuisine_primary"] = df["cuisine"].astype("string").str.split(";").str[0].fillna(df["cuisine_inferred"])
df["menu_source"] = df["page_type"].map({"html_menu": "html", "pdf_only": "pdf"}).fillna("none")

df["vegan_option"] = combine(df["vegan"], osm_yes(df, "diet:vegan"))
df["halal_option"] = combine(df["halal"], osm_yes(df, "diet:halal"))
df["gluten_free_option"] = combine(df["gluten_free"], osm_yes(df, "diet:gluten_free"))
df["high_protein_flag"] = df["high_protein"].astype("boolean")
df["date_acquired"] = df["date"]
df["source_flags"] = "osm|scrape"

cols = ["restaurant_id", "name", "lat", "lon", "is_chain", "brand", "cuisine_primary", "website",
        "menu_source", "n_menu_items", "median_entree_price", "vegan_option", "halal_option",
        "gluten_free_option", "high_protein_flag", "neighborhood_id", "nbhd_income_quartile", "date_acquired", "source_flags"]
df[cols].to_csv(DATA / "restaurants_raw.csv", index=False)
print(df[cols].isna().sum().to_string())
print("Saved data/restaurants_raw.csv", len(df), "rows")
