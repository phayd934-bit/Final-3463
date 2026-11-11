"""Days 16-21: run extraction over every cached page.
Output: data/items.csv (one row per menu item) and data/flags.csv (one row per restaurant).
"""
import pandas as pd
from config import *
from extractors import *


def read(name):
    if isinstance(name, str) and name and (HTML_DIR / name).exists():
        return (HTML_DIR / name).read_text(encoding="utf-8", errors="ignore")
    return None


log = read_log()
log = log[log.status == "ok"]
items_out, flags_out = [], []

for r in log.itertuples():
    home, menu = read(r.home_file), read(r.menu_file)
    if not (home or menu):
        continue
    main_html = menu or home
    # prices without a $ are only trusted on a menu page, never the home page
    for it in parse_items(page_lines(main_html), allow_bare=menu is not None):
        items_out.append({"restaurant_id": r.restaurant_id, **it})
    full_text = " ".join(" ".join(page_lines(h)) for h in (menu, home) if h)
    flags_out.append({"restaurant_id": r.restaurant_id, **dietary_flags(full_text),
                      "high_protein": protein_flag(full_text),
                      "cuisine_inferred": infer_cuisine(full_text)})

pd.DataFrame(items_out).to_csv(DATA / "items.csv", index=False)
pd.DataFrame(flags_out).to_csv(DATA / "flags.csv", index=False)
print(f"{len(items_out)} items from {len(flags_out)} restaurants")
