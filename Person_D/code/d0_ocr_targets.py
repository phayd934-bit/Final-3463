"""Step D0: decide WHICH restaurants are worth running OCR on.

OCR is only useful where B's HTML scraper and C's PDF extraction found no prices. Tiers:
  1  menu page was read (flags known) but no prices were found  -> prices are probably in a picture
  2  site only offers PDF menus and Person C has no items for it -> maybe a scanned/image PDF
  3  nothing was read at all (site down, JS-only, no menu link)  -> last resort, low yield
Platform sites (Facebook, Instagram, ...) are skipped because their terms forbid scraping.

Run:  python d0_ocr_targets.py
"""
import pandas as pd
from d_common import *

b = pd.read_csv(B_CLEAN_CSV)
base = pd.read_csv(BASE_CSV, usecols=["restaurant_id", "amenity_type"])
c_ids = set(pd.read_csv(C_ITEMS_CSV).restaurant_id) if C_ITEMS_CSV.exists() else set()
links = pd.read_csv(C_LINKS_CSV) if C_LINKS_CSV.exists() else pd.DataFrame(columns=["restaurant_id"])
pdf_link_ids = set(links.restaurant_id)

b = b.merge(base, on="restaurant_id", how="left")
priced = b["n_menu_items"].fillna(0) > 0
text_read = b["high_protein_flag"].notna()        # B sets flags only when menu text was obtained

t = b[~priced & ~b.restaurant_id.isin(c_ids)].copy()
t["tier"] = 3
t.loc[t.menu_source.eq("pdf"), "tier"] = 2
t.loc[text_read.loc[t.index] & t.menu_source.ne("pdf"), "tier"] = 1
t["reason"] = t.tier.map({1: "menu text read, no prices found (likely image menu)",
                          2: "PDF-only menu, no extracted items from Person C",
                          3: "no menu text obtained"})
t["has_pdf_link_from_C"] = t.restaurant_id.isin(pdf_link_ids)
t["platform_site"] = t.website.astype(str).str.contains(PLATFORM_HOSTS)
out = t[~t.platform_site].sort_values(["tier", "restaurant_id"])
out = out[["restaurant_id", "name", "website", "is_chain", "menu_source", "tier", "reason",
           "has_pdf_link_from_C", "neighborhood_id", "nbhd_income_quartile"]]
out.to_csv(OCR_TARGETS, index=False)

print(f"B file: {len(b)} restaurants | priced menus: {int(priced.sum())} | C covers: {len(c_ids)}")
print(f"OCR targets: {len(out)} (skipped {int(t.platform_site.sum())} platform sites)")
print(out.groupby(["tier", "reason"]).size().to_string())
log_step("d0_ocr_targets", targets=len(out), by_tier=out.tier.value_counts().to_dict(),
         skipped_platform=int(t.platform_site.sum()))
