"""Step D4: hand-check OCR results against the real menu images and report accuracy.

  python d4_validate_ocr.py make      -> outputs/ocr_validation_sheet.csv  (15 random OCR restaurants)
  (open each image_url in a browser and fill the 'true_*' columns BY HAND; leave blank if unreadable)
  python d4_validate_ocr.py score     -> outputs/ocr_validation_scores.csv + a sentence for the report

true_n_dishes        number of main dishes with a price on the menu (ignore add-ons, like Person B)
true_median_price    median of each dish's lowest price (type the prices into a calculator)
true_vegan/halal/gluten_free/high_protein   TRUE if the menu says so, FALSE if not
"""
import sys

import numpy as np
import pandas as pd

from d_common import *

SHEET = OUTPUTS / "ocr_validation_sheet.csv"
SCORES = OUTPUTS / "ocr_validation_scores.csv"
FLAGS = ["vegan", "halal", "gluten_free", "high_protein"]


def make(n=15):
    d = pd.read_csv(D_OCR_MENUS)
    if d.empty:
        raise SystemExit("data/D_ocr_menus.csv is empty - run d1 and d2 on real menus first.")
    names = pd.read_csv(BASE_CSV, usecols=["restaurant_id", "name", "website"])
    s = d.merge(names, on="restaurant_id").sample(min(n, len(d)), random_state=42)
    s = s.rename(columns={"n_menu_items": "ocr_n_dishes", "median_entree_price": "ocr_median_price",
                          "vegan_option": "ocr_vegan", "halal_option": "ocr_halal",
                          "gluten_free_option": "ocr_gluten_free", "high_protein_flag": "ocr_high_protein"})
    for c in ["true_n_dishes", "true_median_price"] + [f"true_{f}" for f in FLAGS] + ["notes"]:
        s[c] = ""
    cols = ["restaurant_id", "name", "image_urls", "ocr_n_dishes", "ocr_median_price", "ocr_vegan", "ocr_halal",
            "ocr_gluten_free", "ocr_high_protein", "ocr_mean_conf"] + [c for c in s if c.startswith("true_")] + ["notes"]
    s[cols].to_csv(SHEET, index=False)
    print(f"Wrote {SHEET} ({len(s)} restaurants). Fill the true_* columns by hand, then run: score")


def score():
    s = pd.read_csv(SHEET)
    s = s[s.true_median_price.notna() | s.true_n_dishes.notna() | s.true_vegan.notna()]
    if s.empty:
        raise SystemExit("No filled rows found in the validation sheet.")
    rows = []
    p = s.dropna(subset=["true_median_price"])
    p = p.assign(err=(p.ocr_median_price - p.true_median_price))
    has = p.ocr_median_price.notna()
    rows.append({"metric": "median price within 10% of truth", "n": len(p),
                 "value": round(float((p.err.abs() / p.true_median_price <= 0.10)[has].sum() / max(len(p), 1)), 3)})
    rows.append({"metric": "median price mean absolute error ($)", "n": int(has.sum()),
                 "value": round(float(p.err.abs()[has].mean()), 2) if has.any() else np.nan})
    d = s.dropna(subset=["true_n_dishes"])
    d = d[d.true_n_dishes > 0]
    rows.append({"metric": "dish recall (OCR dishes / true dishes, capped at 1)", "n": len(d),
                 "value": round(float(np.minimum(d.ocr_n_dishes.fillna(0) / d.true_n_dishes, 1).mean()), 3) if len(d) else np.nan})
    tot_ok = tot_n = 0
    for f in FLAGS:
        x = s.dropna(subset=[f"true_{f}"])
        t = x[f"true_{f}"].astype(str).str.lower().isin(["true", "yes", "1"])
        o = pd.Series(x[f"ocr_{f}"]).astype(str).str.lower().isin(["true", "yes", "1"])
        ok = int((t == o).sum())
        rows.append({"metric": f"{f} flag accuracy", "n": len(x), "value": round(ok / max(len(x), 1), 3)})
        tot_ok, tot_n = tot_ok + ok, tot_n + len(x)
    rows.append({"metric": "all dietary/protein flags accuracy", "n": tot_n, "value": round(tot_ok / max(tot_n, 1), 3)})
    out = pd.DataFrame(rows)
    out.to_csv(SCORES, index=False)
    print(out.to_string(index=False))
    log_step("d4_validate_ocr", restaurants_checked=len(s), scores=out.set_index("metric").value.to_dict())


if __name__ == "__main__":
    {"make": make, "score": score}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
