"""Days 23-25: manual validation against the live menus.
  python 08_validation.py make    -> data/validation_restaurants.csv + data/validation_items.csv
  (fill the blank columns by hand: 1 = yes/correct, 0 = no/wrong; add a note when useful)
  python 08_validation.py score   -> accuracy rates + list of wrong items (look for repeated causes)
Column 'half' = 1 for the first sitting, 2 for the second.
Restaurants with picked = "random" give the accuracy rates. picked = "protein_check" are the
few restaurants flagged high-protein, added so the flag's precision can be checked too.
"""
import sys
import pandas as pd
from config import *

VR, VI = DATA / "validation_restaurants.csv", DATA / "validation_items.csv"
FLAGS = ["vegan", "halal", "gluten_free", "high_protein"]
yes1 = lambda x: str(x).strip().lower() in ("1", "1.0", "true", "yes", "y")
yes = lambda s: s.map(yes1).astype(bool)          # a column of 1/0/True/False -> booleans
filled = lambda s: s.notna() & (s.astype(str).str.strip() != "")


def make(n=15, items_each=5):
    if VR.exists() or VI.exists():
        sys.exit("Validation sheets already exist. Delete them first if you really want new ones "
                 "(this would erase anything you've filled in).")
    items = pd.read_csv(DATA / "items.csv", keep_default_na=False)
    items["price"] = items["price"].astype(float)
    flags = pd.read_csv(DATA / "flags.csv")
    log = read_log()[["restaurant_id", "menu_url"]]
    sample = pd.read_csv(SAMPLE_OK)[["restaurant_id", "name", "website", "is_chain"]]

    ids = items.restaurant_id.drop_duplicates().sample(n, random_state=SEED)
    protein = flags.loc[flags.high_protein.astype(str).str.lower().eq("true") &
                        ~flags.restaurant_id.isin(ids), "restaurant_id"]
    picked = pd.concat([pd.DataFrame({"restaurant_id": ids, "picked": "random"}),
                        pd.DataFrame({"restaurant_id": protein, "picked": "protein_check"})])

    r = (picked.merge(sample, on="restaurant_id").merge(log, on="restaurant_id", how="left")
               .merge(flags[["restaurant_id"] + FLAGS], on="restaurant_id").reset_index(drop=True))
    r["half"] = (r.index >= (len(r) + 1) // 2).astype(int) + 1
    for c in FLAGS:
        r[f"true_{c}"] = ""        # 1/0: does the real menu EXPLICITLY say this? (see instructions)
    r["notes"] = ""
    r.to_csv(VR, index=False)

    rows = (items[items.restaurant_id.isin(ids)]
            .groupby("restaurant_id").sample(frac=1, random_state=SEED)
            .groupby("restaurant_id").head(items_each))
    rows = rows.merge(r[["restaurant_id", "name", "half"]], on="restaurant_id")
    rows = rows[["half", "restaurant_id", "name", "item_name", "variant", "price"]].assign(
        price_correct="", name_correct="", notes="").sort_values(["half", "name"])
    rows.to_csv(VI, index=False)
    print(f"Wrote {len(r)} restaurants ({(r.picked == 'random').sum()} random + "
          f"{(r.picked == 'protein_check').sum()} protein checks) and {len(rows)} items to check")


def acc(pred, truth):
    return (yes(pred) == yes(truth)).mean()


def score():
    r, i = pd.read_csv(VR, dtype=str), pd.read_csv(VI, dtype=str)
    i = i[filled(i.price_correct)]
    if not len(i):
        sys.exit("No price_correct values filled in yet. Fill the sheets, save, then score again.")
    print(f"Price accuracy: {yes(i.price_correct).mean():.1%} on {len(i)} items "
          f"from {i.restaurant_id.nunique()} restaurants")
    n = i[filled(i.name_correct)]
    if len(n):
        print(f"Name accuracy:  {yes(n.name_correct).mean():.1%} on {len(n)} items")

    rand = r[r.picked == "random"]
    print("\nFlag accuracy (random restaurants):")
    for c in FLAGS:
        sub = rand[filled(rand[f"true_{c}"])]
        if not len(sub):
            continue
        tp = (yes(sub[c]) & yes(sub[f"true_{c}"])).sum()
        fp = (yes(sub[c]) & ~yes(sub[f"true_{c}"])).sum()
        fn = (~yes(sub[c]) & yes(sub[f"true_{c}"])).sum()
        print(f"  {c:12s} {acc(sub[c], sub[f'true_{c}']):6.1%} on {len(sub):2d}   "
              f"(missed: {fn}, false alarms: {fp}, correctly found: {tp})")

    pc = r[(r.picked == "protein_check") & filled(r.true_high_protein)]
    if len(pc):
        print(f"\nHigh-protein precision check: {yes(pc.true_high_protein).sum()} of {len(pc)} "
              "flagged restaurants really make a protein claim")

    wrong = i[~yes(i.price_correct)]
    if len(wrong):
        print("\nWrong prices (look for repeated causes):")
        print(wrong[["name", "item_name", "variant", "price", "notes"]].fillna("").to_string(index=False))
    if len(n) and (~yes(n.name_correct)).any():
        print("\nWrong names:")
        print(n[~yes(n.name_correct)][["name", "item_name", "variant", "price", "notes"]]
              .fillna("").to_string(index=False))


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]]()
