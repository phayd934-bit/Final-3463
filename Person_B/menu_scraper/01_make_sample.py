"""Days 3-4: drop unscrapable sites, draw a stratified sample.
Input : data/scrape_candidates.csv from Person A
        columns: restaurant_id, name, website, amenity_type, is_chain, neighborhood_id,
                 neighborhood_name, nbhd_income_quartile, website_host, platform_site
Output: data/sample.csv
"""
# Don't need import pandas as pd because the line below copies
# every public name
from config import *

df = pd.read_csv(OSM_FILE)
print("Candidates from Person A:", len(df))

# Facebook / Instagram / Google Sites pages are not real menu sites and have their own terms.
df = df[~df["platform_site"]].copy()
df = df[df["website"].notna() & df["name"].notna()]
df["website"] = df["website"].map(clean_url)
df = df.drop_duplicates("restaurant_id")
print("Scrapable (no platform sites, has name):", len(df))
print("Unique websites:", df["website"].nunique(), "(chains share one site, so the scraper fetches it once)")

sizes = df.groupby("neighborhood_id").size()
print(f"\nNeighborhoods: {len(sizes)} | with 1-2 restaurants: {(sizes < 3).sum()} | with 10+: {(sizes >= 10).sum()}")

# Proportional per neighborhood, at least 1 each. (A minimum of 3 would exceed the target:
# with 152 neighborhoods that alone is ~450 sites.)
frac = min(1.0, TARGET_SAMPLE / len(df))
parts = []
for nid, g in df.groupby("neighborhood_id"):
    n = min(len(g), max(1, round(len(g) * frac)))
    parts.append(g.sample(n=n, random_state=SEED))
sample = pd.concat(parts).reset_index(drop=True)

sample.to_csv(SAMPLE_FILE, index=False)
print(f"\nSaved {len(sample)} rows -> {SAMPLE_FILE}")
print("\nChain vs independent:\n", sample["is_chain"].value_counts().to_string())
print("\nIncome quartile:\n", sample["nbhd_income_quartile"].value_counts(dropna=False).to_string())
print("\nAmenity type:\n", sample["amenity_type"].value_counts().to_string())
