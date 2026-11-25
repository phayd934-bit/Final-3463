import pandas as pd

from d_common import D_OCR_MENUS, OUTPUTS, log_step

restaurant_id = "node/10557465354"
retest_dir = OUTPUTS / "aidas_ocr_retest"
review_path = retest_dir / "aidas_ocr_price_review.csv"

main = pd.read_csv(D_OCR_MENUS, dtype=str, keep_default_na=False)
retest = pd.read_csv(retest_dir / "D_ocr_menus.csv", dtype=str)
review = pd.read_csv(review_path, encoding="utf-8-sig")
candidates = pd.read_csv(retest_dir / "ocr_price_candidates.csv")

if not review[["item_name", "price"]].equals(candidates[["item_name", "price"]]):
    raise ValueError("The review sheet does not match this OCR retest.")

if (
    len(retest) != 1
    or retest.iloc[0]["restaurant_id"] != restaurant_id
    or retest.iloc[0]["menu_source"] != "ocr"
    or list(retest.columns) != list(main.columns)
    or not main["restaurant_id"].is_unique
):
    raise ValueError("Check the restaurant ID, OCR source, and CSV structure.")

included = review.loc[review["review_status"].eq("include")]
prices = pd.to_numeric(included["verified_price"], errors="raise")
if prices.empty or not prices.between(1, 150).all():
    raise ValueError("The included rows need verified prices between $1 and $150.")

median_price = round(float(prices.median()), 2)
retest.loc[:, "n_menu_items"] = str(len(prices))
retest.loc[:, "median_entree_price"] = f"{median_price:.2f}"

# Replace any earlier Aida's row so rerunning the script cannot add a duplicate.
updated = pd.concat(
    [main.loc[main["restaurant_id"].ne(restaurant_id)], retest],
    ignore_index=True,
)
temp_path = D_OCR_MENUS.with_suffix(".tmp")
updated.to_csv(temp_path, index=False)
temp_path.replace(D_OCR_MENUS)

log_step(
    "d2_merge_aidas_review",
    restaurant_id=restaurant_id,
    source="ocr_with_manual_pdf_review",
    review_file=str(review_path.relative_to(OUTPUTS.parent)),
    ocr_candidates=len(candidates),
    verified_food_entries=len(prices),
    excluded_candidates=len(candidates) - len(prices),
    median_verified_food_price=median_price,
    total_ocr_restaurants=len(updated),
)
print(f"Saved {len(updated)} restaurants. Aida's: {len(prices)} entries, ${median_price:.2f} median.")