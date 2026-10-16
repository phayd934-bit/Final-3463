"""Days 26-27: clean items and the restaurant table. Send data/restaurants_clean.csv to Person D."""
import re
import pandas as pd
from config import *

MIN_PRICE, MAX_PRICE = 1.0, 150.0   # document these in your report

BRAND_ALIASES = {   # extend after looking at df.brand.value_counts()
    "mcdonalds": "McDonald's", "mcdonald s": "McDonald's", "tim hortons": "Tim Hortons",
    "a w": "A&W", "aw": "A&W", "subway restaurants": "Subway",
}


def norm_brand(b):
    if pd.isna(b):
        return b
    key = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(b).lower())).strip()
    return BRAND_ALIASES.get(key, str(b).strip())


def norm_dietary_text(s):
    s = re.sub(r"\bgluten[\s-]?free\b|\(gf\)|\bGF\b", "gluten-free", s, flags=re.I)
    s = re.sub(r"\bhalaal\b", "halal", s, flags=re.I)
    return s


items = pd.read_csv(DATA / "items.csv")
n0 = len(items)
items["item_name"] = items["item_name"].map(norm_dietary_text)
items["_k"] = items["item_name"].str.lower().str.strip()
items = items.drop_duplicates(["restaurant_id", "_k", "price"]).drop(columns="_k")
n1 = len(items)
items = items[(items.price >= MIN_PRICE) & (items.price <= MAX_PRICE)]
print(f"Items: {n0} raw -> {n1} after dedupe -> {len(items)} after price filter [{MIN_PRICE}, {MAX_PRICE}]")
items.to_csv(DATA / "items_clean.csv", index=False)

df = pd.read_csv(DATA / "restaurants_raw.csv")
if "brand" in df:
    df["brand"] = df["brand"].map(norm_brand)
df = df.drop(columns=["n_menu_items", "median_entree_price"]).merge(
    items.groupby("restaurant_id").agg(n_menu_items=("price", "size"),
                                       median_entree_price=("price", "median")).reset_index(),
    on="restaurant_id", how="left")

# price_tier is Person A's job (quantiles); we leave median price as NaN, never 0, when unknown.
df.to_csv(DATA / "restaurants_clean.csv", index=False)

report = pd.DataFrame({"missing": df.isna().sum(), "pct_missing": (df.isna().mean() * 100).round(1)})
report["handling"] = ("NaN = unknown. Flags are NaN when no menu was scraped (not False). "
                      "Prices outside the allowed range were dropped, not imputed.")
report.to_csv(DATA / "missing_value_report.csv")
print(report.to_string())
