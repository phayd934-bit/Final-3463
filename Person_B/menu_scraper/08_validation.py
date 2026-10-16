"""Days 23-25.
  python 08_validation.py make    -> data/validation_restaurants.csv + validation_items.csv
  (fill the blank columns by hand against the live menus: 1 = correct, 0 = wrong)
  python 08_validation.py score   -> accuracy rates + list of wrong items (look for repeated patterns)
Sheet column 'half' = 1 for day 23, 2 for day 24.
"""
import sys
import pandas as pd
from config import *

VR, VI = DATA / "validation_restaurants.csv", DATA / "validation_items.csv"
yes = lambda x: str(x).strip().lower() in ("1", "true", "yes", "y")


def make(n=15, items_each=5):
    items = pd.read_csv(DATA / "items.csv")
    flags = pd.read_csv(DATA / "flags.csv")
    sample = pd.read_csv(SAMPLE_OK)[["restaurant_id", "name", "website"]]
    ids = items.restaurant_id.drop_duplicates().sample(min(n, items.restaurant_id.nunique()), random_state=SEED)
    r = sample[sample.restaurant_id.isin(ids)].merge(flags, on="restaurant_id").reset_index(drop=True)
    r["half"] = (r.index >= (len(r) + 1) // 2).astype(int) + 1
    for c in ["vegan", "halal", "gluten_free", "high_protein"]:
        r[f"true_{c}"] = ""        # fill 1/0: does the real menu show this?
    r.to_csv(VR, index=False)
    rows = items[items.restaurant_id.isin(ids)].groupby("restaurant_id").sample(frac=1, random_state=SEED).groupby("restaurant_id").head(items_each)
    rows = rows[["restaurant_id", "item_name", "price"]].assign(price_correct="")
    rows.to_csv(VI, index=False)
    print(f"Wrote {len(r)} restaurants and {len(rows)} items to check")


def score():
    r, i = pd.read_csv(VR), pd.read_csv(VI)
    i = i[i.price_correct.notna() & (i.price_correct.astype(str) != "")]
    print(f"Price accuracy: {i.price_correct.map(yes).mean():.1%} on {len(i)} items")
    for c in ["vegan", "halal", "gluten_free", "high_protein"]:
        ok = r[f"true_{c}"].notna() & (r[f"true_{c}"].astype(str) != "")
        sub = r[ok]
        acc = (sub[c].map(yes) == sub[f"true_{c}"].map(yes)).mean() if len(sub) else float("nan")
        print(f"{c:12s} accuracy: {acc:.1%} on {len(sub)} restaurants")
    print("\nWrong prices (look for repeated causes):")
    print(i[~i.price_correct.map(yes)][["restaurant_id", "item_name", "price"]].to_string())


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]]()
