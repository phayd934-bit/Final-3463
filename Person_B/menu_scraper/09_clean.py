"""Days 26-27: clean items and the restaurant table. Send data/restaurants_clean.csv to Person D.
Outputs: data/items_clean.csv, data/restaurants_clean.csv, data/missing_value_report.csv
"""
import re
import pandas as pd
from config import *

MIN_PRICE, MAX_PRICE = 1.0, 150.0   # document these in your report

# Add-ons, extras and substitutions: real prices, but not dishes (about 1 in 4 lines in validation
# were add-ons, fees, combos or set meals). Kept in items_clean, flagged, and left out of the
# restaurant-level item count and median price.
ADDON_RE = re.compile(r"^(?:add|extra|extras|substitute|sub|side of|upgrade|make it|top with)\b|\+\s*$", re.I)

BRAND_ALIASES = {   # extend after looking at df.brand.value_counts()
    "mcdonalds": "McDonald's", "mcdonald s": "McDonald's", "tim hortons": "Tim Hortons",
    "a w": "A&W", "aw": "A&W", "subway restaurants": "Subway", "tha express": "Thai Express",
}

# OSM cuisine tags and the menu-keyword guesses use slightly different words; map to one vocabulary.
CUISINE_MAP = {
    "tex-mex": "mexican", "tex_mex": "mexican", "asian_fusion": "asian", "bar_and_grill": "grill",
    "coffee": "coffee_shop", "cafe": "coffee_shop", "fish_and_chips": "fish_and_chips",
    "middle_eastern": "middle_eastern", "steakhouse": "steak_house",
}


def norm_brand(b):
    if pd.isna(b):
        return b
    key = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(b).lower())).strip()
    return BRAND_ALIASES.get(key, str(b).strip())


def norm_cuisine(c):
    if pd.isna(c):
        return c
    c = str(c).lower().split(";")[0].strip().replace(" ", "_")
    return CUISINE_MAP.get(c, c)


# ---------- items ----------
items = pd.read_csv(DATA / "items.csv", keep_default_na=False)
items["price"] = items["price"].astype(float)
n0 = len(items)
items["item_name"] = items["item_name"].str.strip(" *").str.replace(r"\s+", " ", regex=True)
items["_k"] = items["item_name"].str.lower()
items = items.drop_duplicates(["restaurant_id", "_k", "variant", "price"])
n1 = len(items)
items = items[(items.price >= MIN_PRICE) & (items.price <= MAX_PRICE)]
n2 = len(items)
items["is_addon"] = items["item_name"].str.contains(ADDON_RE)
items.drop(columns="_k").to_csv(DATA / "items_clean.csv", index=False)
print(f"Items: {n0} raw -> {n1} after removing duplicates -> {n2} after price filter "
      f"[{MIN_PRICE}, {MAX_PRICE}] ({items.is_addon.sum()} flagged as add-ons)")

# One price per dish: the lowest (base size), so a pizza in 4 sizes counts once.
dishes = (items[~items.is_addon]
          .assign(_k=lambda d: d.item_name.str.lower())
          .groupby(["restaurant_id", "_k"]).price.min().reset_index())
agg = dishes.groupby("restaurant_id").agg(n_menu_items=("price", "size"),
                                          median_entree_price=("price", "median")).reset_index()

# ---------- restaurants ----------
df = pd.read_csv(DATA / "restaurants_raw.csv")
if "brand" in df:
    df["brand"] = df["brand"].map(norm_brand)
df["cuisine_primary"] = df["cuisine_primary"].map(norm_cuisine)
df = df.drop(columns=["n_menu_items", "median_entree_price"]).merge(agg, on="restaurant_id", how="left")
df["median_entree_price"] = df["median_entree_price"].round(2)
df = df[[c for c in pd.read_csv(DATA / "restaurants_raw.csv", nrows=0).columns]]   # keep schema order

# A menu was read but every priced line was an add-on or out of range (e.g. wings at $0.29 each):
# 0 usable dishes, median price unknown. menu_source stays html because menu text was obtained.
lost = df["menu_source"].eq("html") & df["n_menu_items"].isna()
df.loc[lost, "n_menu_items"] = 0
if lost.any():
    print(f"Note: {lost.sum()} html restaurants have 0 usable dishes after cleaning (n_menu_items = 0)")

# price_tier is Person A's job (quantiles); median price stays NaN, never 0, when unknown.
df.to_csv(DATA / "restaurants_clean.csv", index=False)
print(f"Saved data/restaurants_clean.csv: {len(df)} rows")

# ---------- missing-value report ----------
FLAG_NOTE = ("NaN = unknown: no menu text was obtained (site down, no menu online, or PDF only). "
             "Never False by default. An OSM diet:*=yes tag sets True even without a menu.")
HANDLING = {
    "lat": "Not in Person B's file; Person D fills from the master OSM table.",
    "lon": "Not in Person B's file; Person D fills from the master OSM table.",
    "brand": "NaN = independent restaurant (no OSM brand tag).",
    "cuisine_primary": "OSM cuisine tag (first value); if missing, guessed from menu keywords "
                       "(agrees with OSM 71% where both exist); NaN if neither.",
    "menu_source": "Never missing: html / pdf / none.",
    "n_menu_items": "NaN = no priced menu obtained; 0 = menu read but no usable dishes after cleaning. "
                    "Unique dish names, excluding add-ons.",
    "median_entree_price": f"NaN = no prices (never 0). Median of each dish's lowest price; prices "
                           f"outside [{MIN_PRICE}, {MAX_PRICE}] dropped, not imputed.",
    "vegan_option": FLAG_NOTE, "halal_option": FLAG_NOTE, "gluten_free_option": FLAG_NOTE,
    "high_protein_flag": "NaN = unknown (no menu text). Menu claim or gram figure; marketing claim, "
                         "not verified nutrition.",
    "nbhd_income_quartile": "From Person A's neighbourhood join; NaN where the neighbourhood has no income data.",
    "date_acquired": "Date the page was fetched; NaN never expected.",
}
report = pd.DataFrame({"missing": df.isna().sum(), "pct_missing": (df.isna().mean() * 100).round(1)})
report["handling"] = [HANDLING.get(c, "") for c in report.index]
report.to_csv(DATA / "missing_value_report.csv")
print("\n" + report[["missing", "pct_missing"]].to_string())
print("\nmenu_source:\n" + df["menu_source"].value_counts().to_string())
print(f"\nMedian dish price across restaurants: ${df['median_entree_price'].median():.2f} "
      f"(n={df['median_entree_price'].notna().sum()})")
