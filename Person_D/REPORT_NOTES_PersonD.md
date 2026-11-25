# Report notes: Person D (OCR as 4th modality, integration)

Numbers come from runs on 24 Nov 2026 (see `data/d_log.jsonl`). **[BRACKETS] = fill in after the real-menu OCR run and hand validation.** Rewrite in your own words; the "what I learned" part must be yours.

## Independent acquisition learning: OCR (for the "4th modality" section)
Restaurants publish many menus as pictures or scanned PDFs, so neither Person B's HTML parser nor Person C's PDF text extraction can read them. I taught myself optical character recognition with **Tesseract** (via `pytesseract`) and **OpenCV**, which was not covered in class.
* **Finding targets.** 211 of the 323 scraped restaurants had no extractable prices. 77 had a menu page that was read but contained no prices (most likely a picture), 24 offered only PDFs that Person C had not extracted, and 110 gave no menu text at all. I OCR the first two groups first.
* **Preprocessing.** Convert to grey, upscale small images to about 1,600 px wide, invert light-on-dark text, straighten small rotations, then make two versions (contrast-enhanced and binarised).
* **Recognition.** Two Tesseract page modes (single block, and columns), four runs in total. The run with the highest mean word confidence is kept.
* **Fixing OCR slips.** Prices such as "S12.95", "$ 12 . 95" and "12,95" are repaired. Two-column menus put two dishes on one line, so lines are split after each price (this fix lifted two-column recall from 45% to 80% on test menus).
* **Same rules as B and C.** The OCR text goes through Person B's `extractors.py` and `keywords.py`, so price regex, dietary keywords and the protein flag are identical across HTML, PDF and OCR menus.
* **Sanity test.** On 18 synthetic menus with known answers (9 layouts: dark background, rotation, noise, low resolution, two columns, dot leaders and more) the pipeline found 98% of dishes with 98% precision, got 100% of the dietary/protein flags right, and the restaurant median price within $0.50 in 94% of images. These menus use clean fonts, so this is an **upper bound** on real accuracy, not the real accuracy.
* **Real-menu accuracy:** [N] OCR restaurants hand-checked; median price within 10% for [..]%; flag accuracy [..]%. Typical errors seen: [..] (e.g. "$17.00" read as "$4 7.00", "l" for "i").
* **Contribution:** OCR added [N] restaurants with a price and [N] with dietary flags that no other modality reached (coverage chart in the notebook, section 4).

## Integration (how information from the sources was combined)
* **Key and master list:** Person A's `restaurant_id` (OSM id); all 2,639 restaurants kept, one row each. B's 323 rows all matched the master list; name, chain flag and neighbourhood agreed in 100% of rows.
* **Prices:** the highest-priority source with priced dishes wins (html, then pdf, then ocr). Today 110 come from html, 2 from pdf and [N] from OCR; no restaurant was priced by two sources. Every source uses Person B's rule (median of each dish's lowest price, add-ons excluded, $1 to $150).
* **Dietary and protein flags:** True if any source or an OSM diet tag says so; False only if a menu was actually read and none says so; blank otherwise. No menu is never "no vegan option".
* **Cuisine:** Person A's 22 groups. 21 blanks were filled from Person B's menu-keyword guess after mapping it to A's vocabulary (B's own file used raw OSM words such as "pizza", which would have split the groups).
* **Provenance:** `menu_source`, `menu_status`, `menu_date_acquired`, `source_flags` on every row.
* **Tested hand-off:** Person A's `a4_transform.py --integrated` runs on the file without errors.

## Coverage (denominators matter)
* 2,639 restaurants; 1,166 (44%) have a website; Person B tried 323 of those (28%).
* Of the 323: menu text read for 201 (62%), priced menus for 112 (35%). Dietary flags are known for about 62 to 63% and the protein flag for 201 (62%).
* The other 2,316 restaurants have **no menu data by design**, so dietary and price findings describe the scraped sample, not all of Calgary.
* 12 PDF-only menus are still waiting for Person C (only 2 restaurants were extracted from 16 downloaded PDFs).

## Data quality, bias and limitations (D's part)
* **Sample skews:** quartile counts in the sample are Q1 124, Q2 61, Q3 60, Q4 24 (Person A advised including all 72 Q4 candidates). Only **6 Q4 restaurants have a price** and 17 have dietary flags, so Q4 results are very uncertain.
* **Protein sub-question is thin:** 3 restaurants of 201 make a "high protein" claim (all independents, 0 of 65 chains). Report counts and confidence intervals, and say the comparison is inconclusive rather than "chains have fewer".
* **Price definition:** B's median of each dish's lowest price keeps sides (minimum $2.25), so it is a typical *dish* price, not strictly an entree price. The team's SCHEMA says "main dishes only"; this difference should be stated.
* **Menus skew** toward restaurants with websites, which skew toward chains and higher-income areas; menu snapshots date from 5 to 6 Nov 2026 and go stale.
* **OCR limits:** stylised fonts, photos of menus, handwritten boards and low-resolution images lower accuracy; OCR never reads dishes that are only shown in photos. Flags need at least 80 characters of text at mean confidence 40 or more, otherwise they stay blank.
* "High protein" is a marketing claim, not verified nutrition.

## Ethics and legal (OCR and integration)
* Only publicly posted menu images were downloaded, once each, cached, with robots.txt checked, a 3-second delay and an honest user agent with contact details. Platform sites (Facebook, Instagram, delivery apps) are skipped.
* Images are used only to extract menu facts (dish names, prices, dietary words); the images themselves are not redistributed in the dataset. [Keep raw images out of the public GitHub repo.]
* The merged data carries OSM's ODbL licence (attribution to OpenStreetMap contributors; derived databases stay ODbL), plus the Statistics Canada and City of Calgary open licences from Person A. Menu prices are facts, but the team should not republish menu text.
* No personal data is collected; business names and addresses come from OSM.

## Decisions the team still needs to make (tell Ella, Daheem and Peter)
1. Price definition: keep B's rule, or recompute entrees only.
2. Person C: deliver the other PDF menus (12 are waiting).
3. Person A: the integrated file's `source_flags` includes the new modality tags; `a4_transform.py` currently keeps its own `source_flags`, so ask whether to keep the extended tags in the final CSV.
